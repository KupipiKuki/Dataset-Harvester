"""Regression tests for SRC-RETIRE-1 — the ``--retire-source`` operator
exclusion lever (coder handoff 2026-12-04, executing the promotion-review
ruling that excludes 9 unvalidatable sources from the release inventory).

Acceptance coverage (handoff §2):

1. ``--retire-source <ds> --retire-note R --retired-by I [--category C]``
   removes every (dataset, category) row from the category's materialized
   ``train.jsonl``/``eval.jsonl`` views — across ALL revisions — rewriting
   atomically (sibling .tmp + rename) with every surviving segment
   byte-for-byte verbatim (content AND its own terminator: mixed CRLF/LF,
   unterminated tails, blank and torn lines, raw U+2028 payloads).
2. The retirement lands in the ``retired_sources`` ledger (dataset,
   category, revision current at retirement, rows removed per view,
   retired_by, note, retired_at UTC); the v8 -> v9 migration is safe on a
   fresh DB and on an existing (pre-9) DB, including through the CLI path.
3. A subsequent ``--export-check`` no longer counts the retired dataset
   as a contributor (views are the contributor authority — state row,
   staging and sidecars all remain) and the report carries the exclusion
   with its rationale in a top-level ``retired_sources`` section.
4. Idempotent: re-retiring succeeds with 0 rows removed, views byte-
   identical, and the ledger row (incl. its original retired_at/counts)
   untouched.
5. Staging files, provenance sidecars, the quarantine view and
   revised.jsonl are never touched (the --recover preserve-staging
   discipline); the views are emptied, never deleted (an empty readable
   view stays valid to the gate).
6. Lock-guarded under its own mode name ("retire-source"): a held harvest
   lock refuses with RUN_EXIT_LOCKED before any removal; the action is
   offline (no Hub client) and exits after itself.

Every lever case runs through the CLI boundary (``gh.run([...])``), so the
whole file fails against the pre-fix binary (``--retire-source`` does not
exist there; ``test_retire_flags_are_documented_in_help`` is the explicit
pre-fix regression proof). Mirrors the suite's fixture conventions
(mirrored-not-imported doubles); no network access.
"""

import json
import sqlite3
import sys
from datetime import datetime
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import gemma_dataset_harvester as gh
from gemma_dataset_harvester import HarvesterStateDB

NOTE = "upstream removed the train split; requalification report 2026-12-04"
BY = "Jason Cheers (operator, owner)"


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


def _record(ds_id: str, sha: str, tag: str, full_code: Optional[str] = None) -> Dict[str, Any]:
    return {
        "full_code": full_code if full_code is not None else f"def fn_{tag}():\n    return 1\n",
        "source_dataset": ds_id, "sha": sha, "header": f"# {tag}",
    }


def _line_bytes(rec: Dict[str, Any], term: str = "\n") -> bytes:
    """One writer-shaped JSONL line (ensure_ascii=False, like
    _atomic_write_jsonl) with an explicit terminator, as raw bytes."""
    return (json.dumps(rec, ensure_ascii=False) + term).encode("utf-8")


def _stage_contributor(
    cat_dir: Path, db: HarvesterStateDB, ds_id: str, sha: str, staged: List[Dict[str, Any]]
) -> None:
    """Hand-craft a fully VALID gate contributor (iter5's shape): corpus
    staging + pinned provenance sidecar bound to the staged bytes + state
    row with a recorded split — the shapes a completed pinned harvest
    leaves behind. The caller materializes the views separately."""
    (cat_dir / "staging").mkdir(parents=True, exist_ok=True)
    staging_path = gh._corpus_staging_path(cat_dir, ds_id, sha)
    gh._atomic_write_jsonl(staging_path, staged)
    gh._atomic_write_json(
        gh._provenance_path(cat_dir, ds_id, sha),
        {
            "schema": gh.PROVENANCE_SCHEMA_VERSION,
            "dataset_id": ds_id, "revision": sha, "split": "train",
            "split_role": "train", "config": None,
            "source_row_locator": gh._SOURCE_ROW_LOCATOR,
            "rows_scanned": len(staged), "records_staged": len(staged),
            "quarantined_staged": 0, "scan_truncated": False,
            "transform_version": gh.HARVESTER_VERSION,
            "revision_pinned_preview": True, "revision_pinned_bulk": True,
            "staging_sha256": gh._file_sha256(staging_path),
            "written_at": "2026-12-04T00:00:00+00:00",
        },
    )
    db.record_result(ds_id, cat_dir.name, "downloads", sha, "2026-01-01",
                     "HARVESTED", records_saved=len(staged),
                     schema_map={"split": "train"}, license="mit")


def _retire_argv(cfg_path: Path, ds_id: str, cat: Optional[str] = None,
                 note: Optional[str] = NOTE, by: Optional[str] = BY) -> List[str]:
    argv = ["--config", str(cfg_path), "--retire-source", ds_id]
    if cat:
        argv += ["--category", cat]
    if note is not None:
        argv += ["--retire-note", note]
    if by is not None:
        argv += ["--retired-by", by]
    return argv


def _gate(out_root: Path, cfg_path: Path) -> Tuple[int, Dict[str, Any]]:
    rc = gh.run(["--config", str(cfg_path), "--export-check"])
    report = json.loads((out_root / "export_gate_report.json").read_text(encoding="utf-8"))
    return rc, report


# ================================================= 0. pre-fix regression proof


def test_retire_flags_are_documented_in_help(capsys):
    """The lever did not exist pre-fix: --help must document all three
    flags (this test fails against the pre-fix binary)."""
    with pytest.raises(SystemExit) as exc:
        gh.run(["--help"])
    assert exc.value.code == 0
    out = capsys.readouterr().out
    assert "--retire-source DATASET_ID" in out
    assert "--retire-note RATIONALE" in out
    assert "--retired-by IDENTITY" in out


def test_retire_requires_note_and_identity(tmp_path):
    """The evidence flags are REQUIRED (a blank rationale/identity is not
    evidence): ValueError before any lock is taken or DB file created —
    and nothing on disk changes."""
    out_root = tmp_path / "o0"
    db_path = tmp_path / "s0.db"
    cfgp = _yaml(tmp_path, "standalone", out_root, db_path, ["physics"])
    cat_dir = out_root / "physics"
    cat_dir.mkdir(parents=True)
    blob = _line_bytes(_record("org/x", "shaX", "x1"))
    (cat_dir / "train.jsonl").write_bytes(blob)

    with pytest.raises(ValueError, match="--retired-by"):
        gh.run(_retire_argv(cfgp, "org/x", "physics", by=None))
    with pytest.raises(ValueError, match="--retire-note"):
        gh.run(_retire_argv(cfgp, "org/x", "physics", note=None))
    with pytest.raises(ValueError, match="--retire-note"):
        gh.run(_retire_argv(cfgp, "org/x", "physics", note="   "))
    assert (cat_dir / "train.jsonl").read_bytes() == blob
    assert not db_path.exists()  # the flag check fires before any state work


# ============================================ 1+5. view removal, byte verbatim


def test_retire_removes_all_rows_preserving_everything_else_byte_exact(tmp_path, monkeypatch, capsys):
    """Criterion 1 + 5: every row of the dataset (BOTH revisions — the
    removal is by dataset, not revision) disappears from train/eval;
    every surviving segment (other datasets' rows, an old-revision peer
    row, a blank line, a torn line, an unterminated tail, a raw U+2028
    payload) keeps its exact bytes INCLUDING its own terminator; staging,
    sidecars, the quarantine view and revised.jsonl are untouched."""
    monkeypatch.setattr(gh, "HfApi", lambda: pytest.fail("--retire-source must not build the Hub client"))
    out_root = tmp_path / "out-byte"
    db_path = tmp_path / "state-byte.db"
    cfgp = _yaml(tmp_path, "byte", out_root, db_path, ["physics"])
    cat_dir = out_root / "physics"
    cat_dir.mkdir(parents=True)
    db = HarvesterStateDB(str(db_path))
    db.record_result("org/retire", "physics", "downloads", "shaR", "2026-01-01",
                     "HARVESTED", records_saved=9, schema_map={"split": "train"}, license="mit")
    db.close()

    keep1 = _line_bytes(_record("org/keep", "shaK", "k1"))                    # LF
    gone1 = _line_bytes(_record("org/retire", "shaR", "r1"), "\r\n")          # CRLF
    gone2 = _line_bytes(_record("org/retire", "shaOLD", "r2"))                # old revision
    keep2 = _line_bytes(_record("org/keep", "shaK", "k2"), "\r\n")            # CRLF
    torn = b"{not valid json,,,\r\n"
    blank = b"\n"
    unicode_keep = _line_bytes(
        _record("org/other", "shaO", "u1", full_code="def u():\n    s = '\u2028\u0085'\n    return s\n"))
    tail_gone = _line_bytes(_record("org/retire", "shaR", "r3"), "")          # unterminated tail
    train_bytes = keep1 + gone1 + gone2 + keep2 + torn + blank + unicode_keep + tail_gone
    (cat_dir / "train.jsonl").write_bytes(train_bytes)
    (cat_dir / "eval.jsonl").write_bytes(_line_bytes(_record("org/retire", "shaR", "e1"), "\r\n"))
    (cat_dir / "quarantine.jsonl").write_bytes(_line_bytes(_record("org/retire", "shaR", "q1")))
    (cat_dir / "revised.jsonl").write_bytes(_line_bytes(_record("org/retire", "shaR", "v1")))
    staging = cat_dir / "staging"
    staging.mkdir()
    staged = gh._corpus_staging_path(cat_dir, "org/retire", "shaR")
    staged.write_bytes(train_bytes)
    sidecar = gh._provenance_path(cat_dir, "org/retire", "shaR")
    sidecar.write_text('{"schema": "provenance.v2"}', encoding="utf-8")
    before = {
        p: p.read_bytes()
        for p in (staged, sidecar, cat_dir / "quarantine.jsonl", cat_dir / "revised.jsonl")
    }

    assert gh.run(_retire_argv(cfgp, "org/retire", "physics")) == 0
    out = capsys.readouterr().out
    assert "RETIRED org/retire [physics] revision shaR: removed 3 train + 1 eval row(s)" in out

    # Survivors byte-exact: original minus the four retired segments, in
    # order, terminators untouched.
    assert (cat_dir / "train.jsonl").read_bytes() == keep1 + keep2 + torn + blank + unicode_keep
    assert (cat_dir / "eval.jsonl").read_bytes() == b""  # emptied, never deleted
    assert (cat_dir / "eval.jsonl").exists()
    # Untouched neighbours (criterion 5).
    for path, blob in before.items():
        assert path.read_bytes() == blob, path
    # No .tmp residue from the atomic rewrite.
    assert not (cat_dir / "train.jsonl.tmp").exists()

    db = HarvesterStateDB(str(db_path))
    try:
        ledger = db.get_retired_source("org/retire", "physics")
    finally:
        db.close()
    assert ledger is not None
    assert ledger["sha"] == "shaR"  # revision CURRENT at retirement (state row)
    assert ledger["rows_removed_train"] == 3
    assert ledger["rows_removed_eval"] == 1
    assert ledger["retired_by"] == BY
    assert ledger["note"] == NOTE
    parsed = datetime.fromisoformat(ledger["retired_at"])
    assert parsed.utcoffset() is not None  # stored as UTC-aware ISO


def test_retire_never_rewrites_when_nothing_matches(tmp_path, capsys):
    """A view the dataset never contributed to stays byte-identical (the
    filter skips the rewrite entirely — no crash-window churn, and this
    is what makes the second call a true no-op)."""
    out_root = tmp_path / "out-noop"
    db_path = tmp_path / "state-noop.db"
    cfgp = _yaml(tmp_path, "noop", out_root, db_path, ["physics"])
    cat_dir = out_root / "physics"
    cat_dir.mkdir(parents=True)
    train = cat_dir / "train.jsonl"
    blob = _line_bytes(_record("org/keep", "shaK", "k1"), "\r\n") + b"\xff\xfe invalid utf8 line\n"
    train.write_bytes(blob)
    db = HarvesterStateDB(str(db_path))
    db.record_result("org/elsewhere", "physics", "downloads", "s", "t", "HARVESTED")
    db.close()

    assert gh.run(_retire_argv(cfgp, "org/absent", "physics")) == 0
    assert "nothing to retire" in capsys.readouterr().out
    assert train.read_bytes() == blob


# ============================================================ 4. idempotency


def test_retire_is_idempotent_no_ledger_churn(tmp_path, capsys):
    """Second retirement of the same (dataset, category): exit 0, 0 rows
    removed, views byte-identical to the post-first state, and the ledger
    row — counts, note, retired_at — completely unchanged."""
    out_root = tmp_path / "out-idem"
    db_path = tmp_path / "state-idem.db"
    cfgp = _yaml(tmp_path, "idem", out_root, db_path, ["physics"])
    cat_dir = out_root / "physics"
    cat_dir.mkdir(parents=True)
    (cat_dir / "train.jsonl").write_bytes(
        _line_bytes(_record("org/retire", "shaR", "r1")) + _line_bytes(_record("org/keep", "shaK", "k1")))
    (cat_dir / "eval.jsonl").write_bytes(_line_bytes(_record("org/retire", "shaR", "e1")))
    db = HarvesterStateDB(str(db_path))
    db.record_result("org/retire", "physics", "downloads", "shaR", "2026-01-01",
                     "HARVESTED", records_saved=3, license="mit")
    db.close()

    assert gh.run(_retire_argv(cfgp, "org/retire", "physics")) == 0
    capsys.readouterr()
    train_after, eval_after = (cat_dir / "train.jsonl").read_bytes(), (cat_dir / "eval.jsonl").read_bytes()
    db = HarvesterStateDB(str(db_path))
    first = db.get_retired_source("org/retire", "physics")
    db.close()

    assert gh.run(_retire_argv(cfgp, "org/retire", "physics", note="changed mind", by="someone else")) == 0
    assert "already retired" in capsys.readouterr().out
    assert (cat_dir / "train.jsonl").read_bytes() == train_after
    assert (cat_dir / "eval.jsonl").read_bytes() == eval_after
    db = HarvesterStateDB(str(db_path))
    try:
        second = db.get_retired_source("org/retire", "physics")
        rows = db.conn.execute("SELECT count(*) FROM retired_sources").fetchone()[0]
    finally:
        db.close()
    assert second == first  # ledger untouched: no duplicate, no re-stamp
    assert rows == 1


def test_ledger_re_records_after_a_re_materialization(tmp_path):
    """The upsert edge: when rows reappear (a manual/crash-window
    restore — HARDEN-1 compaction filters ledgered rows at
    gemma_dataset_harvester.py:4042-4043) and a retirement removes >0
    again, the ledger row re-records the fresh event counts (one row,
    never a duplicate)."""
    out_root = tmp_path / "out-rerec"
    db_path = tmp_path / "state-rerec.db"
    cfgp = _yaml(tmp_path, "rerec", out_root, db_path, ["physics"])
    cat_dir = out_root / "physics"
    cat_dir.mkdir(parents=True)
    train = cat_dir / "train.jsonl"
    retire_line = _line_bytes(_record("org/retire", "shaR", "r1"))
    train.write_bytes(retire_line + _line_bytes(_record("org/keep", "shaK", "k1")))

    assert gh.run(_retire_argv(cfgp, "org/retire", "physics")) == 0
    db = HarvesterStateDB(str(db_path))
    assert db.get_retired_source("org/retire", "physics")["rows_removed_train"] == 1
    db.close()

    train.write_bytes(retire_line + _line_bytes(_record("org/retire", "shaR2", "r2")))  # rows came back
    assert gh.run(_retire_argv(cfgp, "org/retire", "physics")) == 0
    db = HarvesterStateDB(str(db_path))
    try:
        rows = db.conn.execute("SELECT count(*) FROM retired_sources").fetchone()[0]
        entry = db.get_retired_source("org/retire", "physics")
    finally:
        db.close()
    assert rows == 1
    assert entry["rows_removed_train"] == 2  # the second event, freshly recorded


# ==================================== 3. export-check: contributor gone, report shows it


def test_export_check_drops_retired_contributor_and_surfaces_the_ledger(tmp_path):
    """Views-are-the-authority mapping (reproduced against a fixture DB /
    output tree, not trusted from the handoff): with BOTH contributors
    fully valid (state + staging + pinned sidecar) the gate exits 0 with
    two ALLOWED entries; after retiring one, its entry is GONE — while
    its state row, staging and sidecar all remain on disk — the surviving
    contributor stays ALLOWED, the gate still exits 0 (a retirement is an
    exclusion, not a failure), and the report carries the exclusion with
    its rationale."""
    out_root = tmp_path / "out-gate"
    db_path = tmp_path / "state-gate.db"
    cfgp = _yaml(tmp_path, "gate", out_root, db_path, ["physics"])
    cat_dir = out_root / "physics"
    cat_dir.mkdir(parents=True)
    db = HarvesterStateDB(str(db_path))

    keep_rows = [_record("org/keep", "shaK", f"k{i}") for i in (1, 2, 3)]
    retire_rows = [_record("org/retire", "shaR", f"r{i}") for i in (1, 2)]
    train_rows = keep_rows[:2] + retire_rows[:1]
    eval_rows = keep_rows[2:] + retire_rows[1:]
    (cat_dir / "train.jsonl").write_bytes(b"".join(_line_bytes(r, "\n") for r in train_rows))
    (cat_dir / "eval.jsonl").write_bytes(b"".join(_line_bytes(r, "\n") for r in eval_rows))
    _stage_contributor(cat_dir, db, "org/keep", "shaK", keep_rows)
    _stage_contributor(cat_dir, db, "org/retire", "shaR", retire_rows)
    db.close()

    rc, report = _gate(out_root, cfgp)
    assert rc == 0  # both contributors cleanly allowed pre-retirement
    ds_ids = [e["dataset_id"] for e in report["categories"]["physics"]["contributors"]]
    assert ds_ids == ["org/keep", "org/retire"]
    assert report["rows_considered"] == 5
    assert report["retired_sources"] == []  # key present, empty pre-retirement

    assert gh.run(_retire_argv(cfgp, "org/retire", "physics")) == 0
    rc, report = _gate(out_root, cfgp)
    assert rc == 0
    entries = report["categories"]["physics"]["contributors"]
    assert [e["dataset_id"] for e in entries] == ["org/keep"]  # no org/retire entry
    assert entries[0]["verdict"] == "ALLOWED"
    assert report["rows_considered"] == 3  # only org/keep's rows remain
    retired = report["retired_sources"]
    assert len(retired) == 1
    assert retired[0]["dataset_id"] == "org/retire"
    assert retired[0]["category"] == "physics"
    assert retired[0]["sha"] == "shaR"
    assert retired[0]["rows_removed_train"] == 1 and retired[0]["rows_removed_eval"] == 1
    assert retired[0]["note"] == NOTE and retired[0]["retired_by"] == BY
    # The exclusion left the acquired content in place (criterion 5):
    assert gh._corpus_staging_path(cat_dir, "org/retire", "shaR").exists()
    assert gh._provenance_path(cat_dir, "org/retire", "shaR").exists()
    db = HarvesterStateDB(str(db_path))
    try:
        assert db.dataset_row("org/retire", "physics")["status"] == "HARVESTED"
    finally:
        db.close()


def test_retire_sweep_all_categories_records_only_where_present(tmp_path):
    """Without --category the lever sweeps every configured category and
    records ONE ledger row — in the category that actually holds the
    dataset; the unrelated category gains no phantom row, and its views
    are untouched."""
    out_root = tmp_path / "out-sweep"
    db_path = tmp_path / "state-sweep.db"
    cfgp = _yaml(tmp_path, "sweep", out_root, db_path, ["physics", "chemistry"])
    for cat in ("physics", "chemistry"):
        (out_root / cat).mkdir(parents=True)
    (out_root / "physics" / "train.jsonl").write_bytes(
        _line_bytes(_record("org/retire", "shaR", "r1")) + _line_bytes(_record("org/keep", "shaK", "k1")))
    (out_root / "physics" / "eval.jsonl").write_bytes(b"")
    chem_blob = _line_bytes(_record("org/keep", "shaK", "c1"))
    (out_root / "chemistry" / "train.jsonl").write_bytes(chem_blob)
    (out_root / "chemistry" / "eval.jsonl").write_bytes(b"")

    assert gh.run(_retire_argv(cfgp, "org/retire")) == 0
    assert (out_root / "physics" / "train.jsonl").read_bytes() == _line_bytes(_record("org/keep", "shaK", "k1"))
    assert (out_root / "chemistry" / "train.jsonl").read_bytes() == chem_blob
    db = HarvesterStateDB(str(db_path))
    try:
        rows = db.list_retired_sources()
        assert db.get_retired_source("org/retire", "chemistry") is None
    finally:
        db.close()
    assert [r["category"] for r in rows] == ["physics"]


def test_retire_of_a_state_known_but_viewless_dataset_records_zero_rows(tmp_path):
    """A dataset the category KNOWS (state row) but whose rows are no
    longer in the views is still recorded — the exclusion is the
    evidence-grade decision (rows_removed 0/0), not a file diff."""
    out_root = tmp_path / "out-known"
    db_path = tmp_path / "state-known.db"
    cfgp = _yaml(tmp_path, "known", out_root, db_path, ["physics"])
    (out_root / "physics").mkdir(parents=True)
    db = HarvesterStateDB(str(db_path))
    db.record_result("org/ghost", "physics", "downloads", "shaG", "2026-01-01", "HARVESTED")
    db.close()

    assert gh.run(_retire_argv(cfgp, "org/ghost", "physics")) == 0
    db = HarvesterStateDB(str(db_path))
    try:
        entry = db.get_retired_source("org/ghost", "physics")
    finally:
        db.close()
    assert entry is not None
    assert entry["sha"] == "shaG"
    assert (entry["rows_removed_train"], entry["rows_removed_eval"]) == (0, 0)


# ================================================== 6. lock discipline


def test_retire_refuses_under_a_held_harvest_lock(tmp_path, capsys):
    """Criterion 6: a concurrent run holds the lockfile -> RUN_EXIT_LOCKED,
    one clear refusal, NOTHING removed, and the retirement did not create
    or touch the state DB."""
    out_root = tmp_path / "out-lock"
    db_path = tmp_path / "state-lock.db"
    cfgp = _yaml(tmp_path, "lock", out_root, db_path, ["physics"])
    cat_dir = out_root / "physics"
    cat_dir.mkdir(parents=True)
    blob = _line_bytes(_record("org/retire", "shaR", "r1")) + _line_bytes(_record("org/keep", "shaK", "k1"))
    (cat_dir / "train.jsonl").write_bytes(blob)
    lock_path = gh._run_lock_path({"state_db": str(db_path)})
    lock_path.parent.mkdir(parents=True, exist_ok=True)
    lock_path.write_text(json.dumps({"pid": 4242, "mode": "harvest"}), encoding="utf-8")

    assert gh.run(_retire_argv(cfgp, "org/retire", "physics")) == gh.RUN_EXIT_LOCKED
    out = capsys.readouterr().out
    assert "another harvester run holds the lock" in out and "pid 4242" in out
    assert (cat_dir / "train.jsonl").read_bytes() == blob
    assert not db_path.exists()

    # Once the lock is gone the action proceeds and releases its own lock.
    lock_path.unlink()
    assert gh.run(_retire_argv(cfgp, "org/retire", "physics")) == 0
    assert not lock_path.exists()
    capsys.readouterr()


# ============================================ 2. ledger migration (v8 -> v9)


def test_fresh_db_carries_the_retired_sources_ledger(tmp_path):
    """A database created by this code has the ledger at the current
    schema version from the start (v9 -> v10 came with DEFER-UNVERIFIED-1;
    the retired_sources table itself is unchanged by it)."""
    assert gh.SCHEMA_VERSION == 11
    db = HarvesterStateDB(str(tmp_path / "state-fresh.db"))
    try:
        tables = {row[0] for row in db.conn.execute("SELECT name FROM sqlite_master WHERE type='table'")}
        assert "retired_sources" in tables
        assert db.conn.execute("PRAGMA user_version").fetchone()[0] == gh.SCHEMA_VERSION
        assert db.list_retired_sources() == []
    finally:
        db.close()


def test_existing_v8_db_migrates_in_place(tmp_path):
    """An existing PRE-9 database (no ledger table, user_version 8) gains
    the empty ledger on open, bumps to 9, keeps every existing row, and
    the CLI lever then works on the migrated database."""
    db_path = str(tmp_path / "state-v8.db")
    db = HarvesterStateDB(db_path)
    db.record_result("org/retire", "physics", "downloads", "shaR", "2026-01-01",
                     "HARVESTED", license="mit")
    db.close()
    conn = sqlite3.connect(db_path)
    conn.execute("DROP TABLE retired_sources")
    conn.execute("PRAGMA user_version = 8")
    conn.commit()
    conn.close()

    db = HarvesterStateDB(db_path)
    try:
        tables = {row[0] for row in db.conn.execute("SELECT name FROM sqlite_master WHERE type='table'")}
        assert "retired_sources" in tables
        assert db.conn.execute("PRAGMA user_version").fetchone()[0] == gh.SCHEMA_VERSION
        assert db.dataset_row("org/retire", "physics")["status"] == "HARVESTED"  # data untouched
    finally:
        db.close()

    cfgp = _yaml(tmp_path, "v8", tmp_path / "out-v8", Path(db_path), ["physics"])
    cat_dir = tmp_path / "out-v8" / "physics"
    cat_dir.mkdir(parents=True)
    (cat_dir / "train.jsonl").write_bytes(_line_bytes(_record("org/retire", "shaR", "r1")))
    assert gh.run(_retire_argv(cfgp, "org/retire", "physics")) == 0
    db = HarvesterStateDB(db_path)
    try:
        assert db.get_retired_source("org/retire", "physics")["rows_removed_train"] == 1
    finally:
        db.close()


def test_ledger_validators_fail_loud(tmp_path):
    """Direct-caller discipline (the set_license_decision idiom): blank
    identity/rationale/revision and bogus counts raise instead of writing
    unattributable evidence."""
    db = HarvesterStateDB(str(tmp_path / "state-val.db"))
    try:
        with pytest.raises(ValueError, match="retired_by"):
            db.set_retired_source("org/x", "physics", "sha1", 1, 0, "  ", "note")
        with pytest.raises(ValueError, match="rationale"):
            db.set_retired_source("org/x", "physics", "sha1", 1, 0, "ops", "")
        with pytest.raises(ValueError, match="rows_removed_train"):
            db.set_retired_source("org/x", "physics", "sha1", -1, 0, "ops", "note")
        with pytest.raises(ValueError, match="rows_removed_eval"):
            db.set_retired_source("org/x", "physics", "sha1", 1, True, "ops", "note")
        assert db.list_retired_sources() == []
    finally:
        db.close()
