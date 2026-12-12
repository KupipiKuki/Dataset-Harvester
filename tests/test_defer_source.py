"""Regression tests for DEFER-UNVERIFIED-1 — the ``--defer-source``
recoverable deferral lever (coder handoff 2026-12-04, issued at 941b520).

Acceptance coverage (handoff §2):

1. ``--defer-source <ds> --defer-note R --deferred-by I``-shape CLI: every
   (dataset, category) row moves out of the category's train/eval views
   (byte-verbatim survivors, all revisions) into
   ``<output_dir>/<category>/deferred/<slug>@<sha>__<stamp>.jsonl`` (train
   then eval, file order, raw content+terminator) plus an
   ``<archive>.provenance.json`` sidecar (counts, removed view/line map,
   archive sha256/bytes, duplicate profile, identity, note, UTC, status,
   verification_attempts, deferral_history).
2. The ``deferred_sources`` ledger (schema v10; PK dataset+category; full
   evidence fields incl. archive path/sha/bytes + duplicate profile).
3. ``--export-check`` drops the deferred contributor, carries a top-level
   ``deferred_sources`` section, and exits 0 when the deferral was the
   only blocker; the gate logic is unchanged (retire still works).
4. Idempotent 0-row no-op; re-materialization -> NEW archive + ledger
   update + prior archive preserved + deferral_history chain.
5. Staging / sidecars / quarantine / revised / state untouched; a fully-
   deferred view is emptied, never deleted.
6. Lock mode "defer-source", RUN_EXIT_LOCKED under a held lock, required
   flags validated before any lock/DB/archive work.
7. ``--duplicate-report PATH`` ingestion (valid / absent -> null /
   invalid -> loud failure with nothing touched); the standalone
   bare-flag audit still works (nargs regression guard).
8. ``--help`` documents the four flags (pre-fix regression proof: this
   whole file fails against 941b520, where --defer-source does not exist).
9. SCHEMA_VERSION 11 / HARVESTER_VERSION exec1b1 pins here (the version
   literal moves with every bump; the schema moved 10 to 11 at TOMB-1).
10. HARDEN-2 crash windows: archive + provenance are written BEFORE any
    view rewrite and the ledger row lands last; a window-A crash (at the
    view rewrite) completes by plain re-run (duplicate archive allowed),
    a window-B crash (at the ledger) is recovered from the orphan
    provenance sidecar — no second archive, nothing invented.

Every lever case runs through the CLI boundary (``gh.run([...])``). No
network access; no writes outside tmp_path.
"""

import json
import re
import sqlite3
import sys
from datetime import datetime
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import gemma_dataset_harvester as gh
from gemma_dataset_harvester import HarvesterStateDB

NOTE = "source unverifiable until cross-check; archive kept for verification"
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
    return (json.dumps(rec, ensure_ascii=False) + term).encode("utf-8")


def _stage_contributor(
    cat_dir: Path, db: HarvesterStateDB, ds_id: str, sha: str, staged: List[Dict[str, Any]]
) -> None:
    """Hand-craft a fully VALID gate contributor (the iter5 / retire
    fixture shape): corpus staging + pinned provenance sidecar bound to
    the staged bytes + state row with a recorded split."""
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


def _defer_argv(cfg_path: Path, ds_id: str, cat: Optional[str] = None,
                note: Optional[str] = NOTE, by: Optional[str] = BY,
                dup: Optional[str] = None) -> List[str]:
    argv = ["--config", str(cfg_path), "--defer-source", ds_id]
    if cat:
        argv += ["--category", cat]
    if note is not None:
        argv += ["--defer-note", note]
    if by is not None:
        argv += ["--deferred-by", by]
    if dup is not None:
        argv += ["--duplicate-report", dup]
    return argv


def _gate(out_root: Path, cfg_path: Path) -> Tuple[int, Dict[str, Any]]:
    rc = gh.run(["--config", str(cfg_path), "--export-check"])
    report = json.loads((out_root / "export_gate_report.json").read_text(encoding="utf-8"))
    return rc, report


def _dup_report(path: Path, ds_id: str) -> Dict[str, Any]:
    per_class = {c: 0 for c in gh.DUP_CLASSES}
    block = {
        "rows": 42, "train": 36, "eval": 6,
        "rows_with_duplicates": dict(per_class),
        "internal": dict(per_class),
        "cross_source": dict(per_class),
        "unique_rows": 42,
    }
    report = {
        "schema": gh.DUP_REPORT_SCHEMA_VERSION,
        "mode": "duplicate-report",
        "threshold": 0.9,
        "sources": {ds_id: block, "org/other": {"rows": 10}},
    }
    path.write_text(json.dumps(report), encoding="utf-8")
    return report


def _first_archive(cat_dir: Path) -> Path:
    files = sorted((cat_dir / "deferred").glob("*.jsonl"))
    assert len(files) == 1, files
    return files[0]


# ================================================= 0. pre-fix / flags / help


def test_defer_flags_are_documented_in_help(capsys):
    """Criterion 8: --help documents all four flags. (Fails against the
    pre-fix binary — the flags do not exist there.)"""
    with pytest.raises(SystemExit) as exc:
        gh.run(["--help"])
    assert exc.value.code == 0
    out = capsys.readouterr().out
    assert "--defer-source DATASET_ID" in out
    assert "--defer-note RATIONALE" in out
    assert "--deferred-by IDENTITY" in out
    assert "--duplicate-report" in out


def test_defer_requires_note_and_identity(tmp_path):
    """Criterion 6: --defer-note and --deferred-by are required non-blank,
    validated BEFORE any lock/DB/archive work — views unchanged, no state
    DB file, no lock file, no deferred directory."""
    out_root = tmp_path / "o0"
    db_path = tmp_path / "s0.db"
    cfgp = _yaml(tmp_path, "standalone", out_root, db_path, ["physics"])
    cat_dir = out_root / "physics"
    cat_dir.mkdir(parents=True)
    blob = _line_bytes(_record("org/x", "shaX", "x1"))
    (cat_dir / "train.jsonl").write_bytes(blob)

    with pytest.raises(ValueError, match="--deferred-by"):
        gh.run(_defer_argv(cfgp, "org/x", "physics", by=None))
    with pytest.raises(ValueError, match="--defer-note"):
        gh.run(_defer_argv(cfgp, "org/x", "physics", note=None))
    with pytest.raises(ValueError, match="--defer-note"):
        gh.run(_defer_argv(cfgp, "org/x", "physics", note="   "))
    assert (cat_dir / "train.jsonl").read_bytes() == blob
    assert not db_path.exists()
    assert not gh._run_lock_path({"state_db": str(db_path)}).exists()
    assert not (cat_dir / "deferred").exists()


def test_defer_requires_nonblank_dataset_id(tmp_path):
    """--defer-source "" is a blank dataset: ValueError before any work
    (the record_result ledger guard exists, but the CLI refuses first)."""
    db_path = tmp_path / "s1.db"
    cfgp = _yaml(tmp_path, "blankid", tmp_path / "o1", db_path, ["physics"])
    with pytest.raises(ValueError, match="non-blank DATASET_ID"):
        gh.run(_defer_argv(cfgp, "   ", "physics"))
    assert not db_path.exists()


def test_duplicate_report_path_alone_is_refused(tmp_path):
    """The standalone audit takes the BARE flag; a PATH without
    --defer-source is refused before any work (never silently ignored,
    never an accidental defer)."""
    db_path = tmp_path / "s2.db"
    out_root = tmp_path / "o2"
    cfgp = _yaml(tmp_path, "dupalone", out_root, db_path, ["physics"])
    rep = tmp_path / "dup.json"
    rep.write_text("{}", encoding="utf-8")
    with pytest.raises(ValueError, match="--defer-source"):
        gh.run(["--config", str(cfgp), "--duplicate-report", str(rep)])
    assert not db_path.exists()
    assert not (out_root / "duplicate_report.json").exists()


def test_duplicate_report_bare_flag_with_defer_is_refused(tmp_path):
    """--defer-source ... --duplicate-report WITHOUT a path: ValueError
    before any work (the boolean audit shape is not an input)."""
    db_path = tmp_path / "s3.db"
    out_root = tmp_path / "o3"
    cfgp = _yaml(tmp_path, "dupbare", out_root, db_path, ["physics"])
    cat_dir = out_root / "physics"
    cat_dir.mkdir(parents=True)
    blob = _line_bytes(_record("org/x", "shaX", "x1"))
    (cat_dir / "train.jsonl").write_bytes(blob)
    with pytest.raises(ValueError, match="PATH"):
        gh.run(_defer_argv(cfgp, "org/x", "physics") + ["--duplicate-report"])
    assert (cat_dir / "train.jsonl").read_bytes() == blob
    assert not db_path.exists()


# ================================ 1+5. view move, byte-exact archive, preservation


def test_defer_moves_all_rows_and_archives_them_byte_exact(tmp_path):
    """Criterion 1 + 5: every row of the dataset (BOTH revisions) leaves
    train/eval; survivors keep their exact bytes INCLUDING terminators
    (mixed CRLF/LF, blank, torn, undecodable, unterminated tail); the
    archive is exactly the removed raw segments, train then eval, file
    order; the fully-deferred eval view is EMPTY, never deleted; no .tmp
    residue anywhere."""
    out_root = tmp_path / "out-byte"
    db_path = tmp_path / "state-byte.db"
    cfgp = _yaml(tmp_path, "byte", out_root, db_path, ["physics"])
    cat_dir = out_root / "physics"
    cat_dir.mkdir(parents=True)

    keep1 = _line_bytes(_record("org/keep", "shaK", "k1"))                     # LF
    gone1 = _line_bytes(_record("org/defer", "shaR", "d1"), "\r\n")            # CRLF
    gone2 = _line_bytes(_record("org/defer", "shaOLD", "d2"))                  # old revision
    keep2 = _line_bytes(_record("org/keep", "shaK", "k2"), "\r\n")             # CRLF
    torn = b"{not valid json,,,\r\n"
    blank = b"\n"
    undec = b"\xff\xfe broken utf8\n"
    gone3 = _line_bytes(_record("org/defer", "shaR", "d3"), "")                # unterminated tail
    (cat_dir / "train.jsonl").write_bytes(keep1 + gone1 + gone2 + keep2 + torn + blank + undec + gone3)
    eval1 = _line_bytes(_record("org/defer", "shaR", "e1"), "\r\n")
    (cat_dir / "eval.jsonl").write_bytes(eval1)

    assert gh.run(_defer_argv(cfgp, "org/defer", "physics")) == 0

    assert (cat_dir / "train.jsonl").read_bytes() == keep1 + keep2 + torn + blank + undec
    assert (cat_dir / "eval.jsonl").exists()
    assert (cat_dir / "eval.jsonl").read_bytes() == b""

    archive = _first_archive(cat_dir)
    assert archive.read_bytes() == gone1 + gone2 + gone3 + eval1
    assert archive.name.startswith("org_defer__")  # slugged, never a raw '/'
    assert "/" not in archive.name and "\\" not in archive.name
    sidecar = Path(str(archive) + ".provenance.json")
    assert sidecar.exists()
    # no .tmp residue anywhere under the category
    assert not list(cat_dir.rglob("*.tmp"))


def test_defer_archive_integrity_matches_ledger_and_sidecar(tmp_path):
    """Criterion 1/2: the archive's on-disk sha256 == the ledger
    archive_sha256 == the provenance archive_sha256; archive_bytes agrees;
    the sidecar is valid JSON with the pending-verification shape."""
    out_root = tmp_path / "out-int"
    db_path = tmp_path / "state-int.db"
    cfgp = _yaml(tmp_path, "integrity", out_root, db_path, ["physics"])
    cat_dir = out_root / "physics"
    cat_dir.mkdir(parents=True)
    (cat_dir / "train.jsonl").write_bytes(
        _line_bytes(_record("org/defer", "shaR", "d1"))
        + _line_bytes(_record("org/keep", "shaK", "k1")))
    (cat_dir / "eval.jsonl").write_bytes(b"")

    assert gh.run(_defer_argv(cfgp, "org/defer", "physics")) == 0
    archive = _first_archive(cat_dir)
    sidecar = json.loads(
        Path(str(archive) + ".provenance.json").read_text(encoding="utf-8"))
    db = HarvesterStateDB(str(db_path))
    try:
        entry = db.get_deferred_source("org/defer", "physics")
    finally:
        db.close()
    digest = gh._file_sha256(archive)
    assert digest == entry["archive_sha256"] == sidecar["archive_sha256"]
    assert archive.stat().st_size == entry["archive_bytes"] == sidecar["archive_bytes"]
    assert sidecar["status"] == "pending-verification"
    assert sidecar["verification_attempts"] == []
    assert sidecar["schema"] == gh.DEFER_PROVENANCE_SCHEMA == "deferred-source.v1"
    assert sidecar["harvester_version"] == gh.HARVESTER_VERSION == "0.9.0-exec1b1"


def test_defer_provenance_line_map_points_at_the_original_lines(tmp_path):
    """Criterion 1: removed view/line locations in ARCHIVE ORDER — every
    mapped (view, line) is a dataset row at that original 1-based segment
    position, and concatenating those original segments equals the archive
    byte-for-byte."""
    out_root = tmp_path / "out-map"
    db_path = tmp_path / "state-map.db"
    cfgp = _yaml(tmp_path, "linemap", out_root, db_path, ["physics"])
    cat_dir = out_root / "physics"
    cat_dir.mkdir(parents=True)

    def _segments(data: bytes) -> List[bytes]:
        # re-slice the ORIGINAL bytes with the same newline-exact model
        segs, i, n = [], 0, len(data)
        while i < n:
            j = i
            while j < n and data[j] not in (0x0A, 0x0D):
                j += 1
            if j < n:
                term = data[j:j + 2] if (data[j:j + 2] == b"\r\n") else data[j:j + 1]
            else:
                term = b""
            segs.append(data[i:j] + term)
            i = j + max(len(term), 1)
        return segs

    train_lines = (
        _line_bytes(_record("org/keep", "shaK", "k1"))
        + _line_bytes(_record("org/defer", "shaR", "d1"), "\r\n")
        + b"\n"
        + _line_bytes(_record("org/defer", "shaR", "d2"))
        + _line_bytes(_record("org/defer", "shaR", "d3"), "")
    )
    eval_lines = (
        _line_bytes(_record("org/other", "shaO", "o1"))
        + _line_bytes(_record("org/defer", "shaR", "e1"))
    )
    original_train, original_eval = train_lines, eval_lines
    (cat_dir / "train.jsonl").write_bytes(train_lines)
    (cat_dir / "eval.jsonl").write_bytes(eval_lines)

    assert gh.run(_defer_argv(cfgp, "org/defer", "physics")) == 0
    archive = _first_archive(cat_dir)
    sidecar = json.loads(Path(str(archive) + ".provenance.json").read_text(encoding="utf-8"))
    assert sidecar["removed_lines"] == [
        {"view": "train.jsonl", "line": 2},
        {"view": "train.jsonl", "line": 4},
        {"view": "train.jsonl", "line": 5},
        {"view": "eval.jsonl", "line": 2},
    ]
    rebuilt = b"".join(
        _segments(original_train if loc["view"] == "train.jsonl" else original_eval)[loc["line"] - 1]
        for loc in sidecar["removed_lines"]
    )
    assert rebuilt == archive.read_bytes()


def test_defer_never_rewrites_or_creates_when_nothing_matches(tmp_path, capsys):
    """A view the dataset never contributed to stays byte-identical and
    NO deferred/ directory or archive appears (the no-match sweep costs
    nothing — the same skip discipline as retirement)."""
    out_root = tmp_path / "out-noop"
    db_path = tmp_path / "state-noop.db"
    cfgp = _yaml(tmp_path, "noop", out_root, db_path, ["physics"])
    cat_dir = out_root / "physics"
    cat_dir.mkdir(parents=True)
    blob = _line_bytes(_record("org/keep", "shaK", "k1"), "\r\n") + b"\xff\xfe invalid utf8 line\n"
    (cat_dir / "train.jsonl").write_bytes(blob)
    db = HarvesterStateDB(str(db_path))
    db.record_result("org/elsewhere", "physics", "downloads", "s", "t", "HARVESTED")
    db.close()

    assert gh.run(_defer_argv(cfgp, "org/absent", "physics")) == 0
    assert "nothing to defer" in capsys.readouterr().out
    assert (cat_dir / "train.jsonl").read_bytes() == blob
    assert not (cat_dir / "deferred").exists()


def test_defer_slug_path_safety_keeps_archives_under_deferred(tmp_path):
    """Criterion 1: adversarial dataset ids (raw '/', '..', Windows
    separators, colons, whitespace) slug to inert filenames and the
    archive provably stays inside <category>/deferred/."""
    out_root = tmp_path / "out-slug"
    db_path = tmp_path / "state-slug.db"
    cfgp = _yaml(tmp_path, "slug", out_root, db_path, ["physics"])
    cat_dir = out_root / "physics"
    cat_dir.mkdir(parents=True)
    ids = ["../evil", "a/b/../c", "c:\\d", "..", "or g|h:..", ""]
    nasty_ids = [i for i in ids if i.strip()]
    for k, ds in enumerate(nasty_ids):
        line = _line_bytes(_record(ds, f"shaS{k}", f"s{k}"))
        with open(cat_dir / "train.jsonl", "ab") as fh:
            fh.write(line)

    for k, ds in enumerate(nasty_ids):
        assert gh.run(_defer_argv(cfgp, ds, "physics")) == 0, ds

    deferred = cat_dir / "deferred"
    archives = sorted(deferred.glob("*.jsonl"))
    assert len(archives) == len(nasty_ids)
    for path in archives:
        assert path.parent == deferred
        assert path.resolve().parent == deferred.resolve()
        assert "/" not in path.name and "\\" not in path.name and ".." not in path.name
        assert not path.name.startswith(".")
        assert list(deferred.glob(f"{path.name}.provenance.json"))  # sidecar alongside
    assert not (out_root / "evil.jsonl").exists()  # nothing escaped the category dir


# ============================================================ 2. ledger


def test_defer_ledger_fields_are_complete(tmp_path):
    """Criterion 2: one deferred_sources row with every evidence field;
    PK (dataset_id, category); UTC-aware deferred_at; status pending."""
    out_root = tmp_path / "out-ledger"
    db_path = tmp_path / "state-ledger.db"
    cfgp = _yaml(tmp_path, "ledger", out_root, db_path, ["physics"])
    cat_dir = out_root / "physics"
    cat_dir.mkdir(parents=True)
    (cat_dir / "train.jsonl").write_bytes(
        _line_bytes(_record("org/defer", "shaR", "d1"))
        + _line_bytes(_record("org/defer", "shaR", "d2")))
    (cat_dir / "eval.jsonl").write_bytes(_line_bytes(_record("org/defer", "shaR", "e1")))

    assert gh.run(_defer_argv(cfgp, "org/defer", "physics")) == 0
    db = HarvesterStateDB(str(db_path))
    try:
        entry = db.get_deferred_source("org/defer", "physics")
        rows = db.conn.execute("SELECT count(*) FROM deferred_sources").fetchone()[0]
        pk = db.conn.execute(
            "SELECT sql FROM sqlite_master WHERE name='deferred_sources'").fetchone()[0]
    finally:
        db.close()
    assert rows == 1
    assert "PRIMARY KEY (dataset_id, category)" in pk
    assert entry is not None
    assert entry["dataset_id"] == "org/defer"
    assert entry["category"] == "physics"
    assert entry["revision"] == "shaR"  # no state row -> the single view-row sha
    assert (entry["rows_deferred_train"], entry["rows_deferred_eval"]) == (2, 1)
    assert Path(entry["archive_path"]).exists()
    assert re.fullmatch(r"[0-9a-f]{64}", entry["archive_sha256"])
    assert entry["archive_bytes"] == Path(entry["archive_path"]).stat().st_size
    assert entry["duplicate_profile"] is None  # no --duplicate-report supplied
    assert entry["deferred_by"] == BY
    assert entry["note"] == NOTE
    parsed = datetime.fromisoformat(entry["deferred_at"])
    assert parsed.utcoffset() is not None  # stored as UTC-aware ISO
    assert entry["status"] == "pending-verification"


def test_fresh_db_carries_the_deferred_sources_ledger(tmp_path):
    """Criterion 9 (schema v10): a database created by this code has the
    ledger at the current schema version from the start, empty."""
    assert gh.SCHEMA_VERSION == 11
    db = HarvesterStateDB(str(tmp_path / "state-fresh.db"))
    try:
        tables = {row[0] for row in db.conn.execute("SELECT name FROM sqlite_master WHERE type='table'")}
        assert "deferred_sources" in tables
        assert db.conn.execute("PRAGMA user_version").fetchone()[0] == gh.SCHEMA_VERSION == 11
        assert db.list_deferred_sources() == []
    finally:
        db.close()


def test_existing_v9_db_migrates_in_place(tmp_path):
    """Criterion 2: an existing v9 database (deferred_sources dropped,
    user_version 9, a real retired_sources row + state row) gains the
    empty ledger on open, bumps to v10, keeps every existing row, and
    the CLI lever then works on the migrated database."""
    db_path = str(tmp_path / "state-v9.db")
    db = HarvesterStateDB(db_path)
    db.record_result("org/defer", "physics", "downloads", "shaR", "2026-01-01",
                     "HARVESTED", license="mit")
    db.set_retired_source("org/gone", "physics", "shaG", 5, 2, "ops", "was retired")
    db.close()
    conn = sqlite3.connect(db_path)
    conn.execute("DROP TABLE deferred_sources")
    conn.execute("PRAGMA user_version = 9")
    conn.commit()
    conn.close()

    db = HarvesterStateDB(db_path)
    try:
        tables = {row[0] for row in db.conn.execute("SELECT name FROM sqlite_master WHERE type='table'")}
        assert "deferred_sources" in tables
        assert db.conn.execute("PRAGMA user_version").fetchone()[0] == gh.SCHEMA_VERSION == 11
        assert db.dataset_row("org/defer", "physics")["status"] == "HARVESTED"
        assert db.get_retired_source("org/gone", "physics")["rows_removed_train"] == 5
        assert db.list_deferred_sources() == []
    finally:
        db.close()

    cat_dir = tmp_path / "out-v9" / "physics"
    cat_dir.mkdir(parents=True)
    (cat_dir / "train.jsonl").write_bytes(_line_bytes(_record("org/defer", "shaR", "d1")))
    cfgp = _yaml(tmp_path, "v9", tmp_path / "out-v9", Path(db_path), ["physics"])
    assert gh.run(_defer_argv(cfgp, "org/defer", "physics")) == 0
    db = HarvesterStateDB(db_path)
    try:
        assert db.get_deferred_source("org/defer", "physics")["rows_deferred_train"] == 1
    finally:
        db.close()


def test_ledger_validators_fail_loud(tmp_path):
    """Direct-caller discipline (the set_retired_source idiom): blank
    evidence fields, a malformed archive sha, bogus counts and a
    non-dict duplicate profile raise instead of writing junk."""
    ok = dict(
        dataset_id="org/x", category="physics", revision="sha1",
        rows_deferred_train=1, rows_deferred_eval=0,
        archive_path="p.jsonl", archive_sha256="a" * 64, archive_bytes=7,
        duplicate_profile=None, deferred_by="ops", note="n",
        deferred_at="2026-12-05T00:00:00+00:00", status="pending-verification",
    )
    db = HarvesterStateDB(str(tmp_path / "state-val.db"))
    try:
        for key, bad in (
            ("deferred_by", "  "),
            ("note", ""),
            ("revision", " "),
            ("archive_path", ""),
            ("archive_sha256", "not-hex"),
            ("deferred_at", ""),
            ("status", ""),
            ("rows_deferred_train", -1),
            ("rows_deferred_eval", True),
            ("archive_bytes", "3"),
            ("duplicate_profile", [1, 2]),
            ("dataset_id", " "),
        ):
            kwargs = dict(ok)
            kwargs[key] = bad
            with pytest.raises(ValueError):
                db.set_deferred_source(**kwargs)
        assert db.list_deferred_sources() == []
    finally:
        db.close()


# ==================================== 3. export-check: contributor gone, section


def test_export_check_drops_deferred_contributor_and_adds_section(tmp_path):
    """Criterion 3: with TWO fully valid contributors the gate exits 0;
    after deferring one, its contributor entry is GONE, the surviving
    contributor stays ALLOWED, the gate still exits 0 (a deferral is
    evidence, not a verdict), and the report carries the deferred_sources
    section with the archive/evidence fields — while staging, sidecars
    and the state row remain on disk. The key is always present."""
    out_root = tmp_path / "out-gate"
    db_path = tmp_path / "state-gate.db"
    cfgp = _yaml(tmp_path, "gate", out_root, db_path, ["physics"])
    cat_dir = out_root / "physics"
    cat_dir.mkdir(parents=True)
    db = HarvesterStateDB(str(db_path))
    keep_rows = [_record("org/keep", "shaK", f"k{i}") for i in (1, 2, 3)]
    defer_rows = [_record("org/defer", "shaR", f"d{i}") for i in (1, 2)]
    (cat_dir / "train.jsonl").write_bytes(b"".join(
        _line_bytes(r) for r in keep_rows[:2] + defer_rows[:1]))
    (cat_dir / "eval.jsonl").write_bytes(b"".join(
        _line_bytes(r) for r in keep_rows[2:] + defer_rows[1:]))
    _stage_contributor(cat_dir, db, "org/keep", "shaK", keep_rows)
    _stage_contributor(cat_dir, db, "org/defer", "shaR", defer_rows)
    db.close()

    rc, report = _gate(out_root, cfgp)
    assert rc == 0
    assert [e["dataset_id"] for e in report["categories"]["physics"]["contributors"]] == [
        "org/defer", "org/keep"]
    assert report["deferred_sources"] == []  # key present, empty pre-deferral

    assert gh.run(_defer_argv(cfgp, "org/defer", "physics")) == 0
    rc, report = _gate(out_root, cfgp)
    assert rc == 0
    entries = report["categories"]["physics"]["contributors"]
    assert [e["dataset_id"] for e in entries] == ["org/keep"]
    assert entries[0]["verdict"] == "ALLOWED"
    assert report["rows_considered"] == 3
    deferred = report["deferred_sources"]
    assert len(deferred) == 1
    d = deferred[0]
    assert d["dataset_id"] == "org/defer" and d["category"] == "physics"
    assert d["revision"] == "shaR"
    assert (d["rows_deferred_train"], d["rows_deferred_eval"]) == (1, 1)
    assert Path(d["archive_path"]).exists()
    assert d["archive_sha256"] == gh._file_sha256(Path(d["archive_path"]))
    assert d["archive_bytes"] > 0
    assert d["status"] == "pending-verification"
    assert d["deferred_by"] == BY and d["note"] == NOTE
    assert gh._corpus_staging_path(cat_dir, "org/defer", "shaR").exists()
    assert gh._provenance_path(cat_dir, "org/defer", "shaR").exists()
    db = HarvesterStateDB(str(db_path))
    try:
        assert db.dataset_row("org/defer", "physics")["status"] == "HARVESTED"
    finally:
        db.close()


def test_gate_exits_zero_only_after_the_deferral(tmp_path, capsys):
    """Criterion 3 (the release-train case): a view-only contributor with
    NO state row blocks the gate (STATE_MISSING, exit
    RUN_EXIT_EXPORT_BLOCKED); after the deferral the gate exits 0 with
    the deferral visible in the section and the console line — the gated
    rows moved to the archive, which still holds their exact bytes."""
    out_root = tmp_path / "out-blocked"
    db_path = tmp_path / "state-blocked.db"
    cfgp = _yaml(tmp_path, "blocked", out_root, db_path, ["biology"])
    cat_dir = out_root / "biology"
    cat_dir.mkdir(parents=True)
    blob = b"".join(
        _line_bytes(_record("maximkayo/biology_default_guacomole",
                            "50257098bad1bd9aa246d6e1b1bb2b6bf6416e49", f"b{i}"))
        for i in range(3))
    (cat_dir / "train.jsonl").write_bytes(blob)
    (cat_dir / "eval.jsonl").write_bytes(b"")

    rc, report = _gate(out_root, cfgp)
    assert rc == gh.RUN_EXIT_EXPORT_BLOCKED == 3
    assert report["categories"]["biology"]["contributors"][0]["reason"] == "STATE_MISSING"

    assert gh.run(_defer_argv(cfgp, "maximkayo/biology_default_guacomole", "biology")) == 0
    capsys.readouterr()
    rc, report = _gate(out_root, cfgp)
    assert rc == 0
    assert report["categories"]["biology"]["contributors"] == []
    assert len(report["deferred_sources"]) == 1
    d = report["deferred_sources"][0]
    assert d["revision"] == "50257098bad1bd9aa246d6e1b1bb2b6bf6416e49"
    assert Path(d["archive_path"]).read_bytes() == blob  # every row preserved
    assert "1 deferred source(s) pending verification" in capsys.readouterr().out


def test_defer_and_retire_sections_are_independent(tmp_path):
    """Criterion 3 (no gate change): a retirement and a deferral coexist
    — each section carries its own sources, both datasets are gone from
    the contributors, the gate still exits 0."""
    out_root = tmp_path / "out-both"
    db_path = tmp_path / "state-both.db"
    cfgp = _yaml(tmp_path, "both", out_root, db_path, ["physics"])
    cat_dir = out_root / "physics"
    cat_dir.mkdir(parents=True)
    (cat_dir / "train.jsonl").write_bytes(
        _line_bytes(_record("org/retire", "shaA", "a1"))
        + _line_bytes(_record("org/defer", "shaB", "b1")))
    (cat_dir / "eval.jsonl").write_bytes(b"")
    db = HarvesterStateDB(str(db_path))
    db.record_result("org/retire", "physics", "downloads", "shaA", "2026-01-01", "HARVESTED")
    db.record_result("org/defer", "physics", "downloads", "shaB", "2026-01-01", "HARVESTED")
    db.close()

    assert gh.run(["--config", str(cfgp), "--retire-source", "org/retire",
                   "--retire-note", "gone", "--retired-by", "ops"]) == 0
    assert gh.run(_defer_argv(cfgp, "org/defer", "physics")) == 0
    rc, report = _gate(out_root, cfgp)
    assert rc == 0
    assert [e["dataset_id"] for e in report["retired_sources"]] == ["org/retire"]
    assert [e["dataset_id"] for e in report["deferred_sources"]] == ["org/defer"]
    assert report["categories"]["physics"]["contributors"] == []


# ======================================= 4. idempotency, re-materialization


def test_defer_is_idempotent_no_archive_or_ledger_churn(tmp_path, capsys):
    """Criterion 4: re-deferring is a 0-row no-op — views byte-identical,
    NO new archive file (the deferred/ listing is unchanged, including
    sidecars), the ledger row (archive, sha, deferred_at, counts) stands
    untouched even when note/identity differ on the repeat call."""
    out_root = tmp_path / "out-idem"
    db_path = tmp_path / "state-idem.db"
    cfgp = _yaml(tmp_path, "idem", out_root, db_path, ["physics"])
    cat_dir = out_root / "physics"
    cat_dir.mkdir(parents=True)
    (cat_dir / "train.jsonl").write_bytes(
        _line_bytes(_record("org/defer", "shaR", "d1"))
        + _line_bytes(_record("org/keep", "shaK", "k1")))
    (cat_dir / "eval.jsonl").write_bytes(_line_bytes(_record("org/defer", "shaR", "e1")))

    assert gh.run(_defer_argv(cfgp, "org/defer", "physics")) == 0
    capsys.readouterr()
    train_after = (cat_dir / "train.jsonl").read_bytes()
    eval_after = (cat_dir / "eval.jsonl").read_bytes()
    listing = sorted(p.name for p in (cat_dir / "deferred").iterdir())
    db = HarvesterStateDB(str(db_path))
    first = db.get_deferred_source("org/defer", "physics")
    db.close()

    assert gh.run(_defer_argv(cfgp, "org/defer", "physics", note="changed mind", by="someone else")) == 0
    assert "already deferred" in capsys.readouterr().out
    assert (cat_dir / "train.jsonl").read_bytes() == train_after
    assert (cat_dir / "eval.jsonl").read_bytes() == eval_after
    assert sorted(p.name for p in (cat_dir / "deferred").iterdir()) == listing
    db = HarvesterStateDB(str(db_path))
    try:
        assert db.get_deferred_source("org/defer", "physics") == first
        assert db.conn.execute("SELECT count(*) FROM deferred_sources").fetchone()[0] == 1
    finally:
        db.close()


def test_rematerialization_new_archive_ledger_update_history_chain(tmp_path):
    """Criterion 4: rows re-materialized by a manual view write (a
    crash-window/manual restore — post-HARDEN-1 compaction filters
    ledgered rows) -> a RE-DEFER creates a NEW archive (distinct name),
    UPSERTS the ledger to it, LEAVES the prior archive + sidecar on
    disk byte-identical, and the new provenance chains the prior
    archive sha in deferral_history. A third event chains both priors."""
    out_root = tmp_path / "out-re"
    db_path = tmp_path / "state-re.db"
    cfgp = _yaml(tmp_path, "remat", out_root, db_path, ["physics"])
    cat_dir = out_root / "physics"
    cat_dir.mkdir(parents=True)
    d1 = _line_bytes(_record("org/defer", "shaR", "d1"))
    (cat_dir / "train.jsonl").write_bytes(d1)
    (cat_dir / "eval.jsonl").write_bytes(b"")

    assert gh.run(_defer_argv(cfgp, "org/defer", "physics")) == 0
    archive1 = _first_archive(cat_dir)
    blob1, side1 = archive1.read_bytes(), Path(str(archive1) + ".provenance.json").read_bytes()
    db = HarvesterStateDB(str(db_path))
    led1 = db.get_deferred_source("org/defer", "physics")
    db.close()

    # simulate a crash-window/manual re-materialization with a direct
    # view write — compaction now filters ledgered rows (:4042-4043)
    d2 = _line_bytes(_record("org/defer", "shaR2", "d2"), "\r\n")
    (cat_dir / "train.jsonl").write_bytes(d1 + d2)

    assert gh.run(_defer_argv(cfgp, "org/defer", "physics")) == 0
    archives = sorted((cat_dir / "deferred").glob("*.jsonl"))
    assert len(archives) == 2
    archive2 = [p for p in archives if p != archive1][0]
    assert archive2.read_bytes() == d1 + d2
    # the old archive + sidecar stand untouched
    assert archive1.read_bytes() == blob1
    assert Path(str(archive1) + ".provenance.json").read_bytes() == side1

    db = HarvesterStateDB(str(db_path))
    try:
        led2 = db.get_deferred_source("org/defer", "physics")
        rows = db.conn.execute("SELECT count(*) FROM deferred_sources").fetchone()[0]
    finally:
        db.close()
    assert rows == 1
    assert led2["archive_path"] == str(archive2)
    assert led2["archive_sha256"] != led1["archive_sha256"]
    assert (led2["rows_deferred_train"], led2["rows_deferred_eval"]) == (2, 0)

    prov2 = json.loads(Path(str(archive2) + ".provenance.json").read_text(encoding="utf-8"))
    assert [h["archive_sha256"] for h in prov2["deferral_history"]] == [led1["archive_sha256"]]
    assert prov2["deferral_history"][0]["archive_path"] == str(archive1)
    assert prov2["deferral_history"][0]["archive_bytes"] == led1["archive_bytes"]

    # third event chains BOTH priors (the sidecar chain, not just the ledger)
    (cat_dir / "train.jsonl").write_bytes(d1)
    assert gh.run(_defer_argv(cfgp, "org/defer", "physics")) == 0
    archives = sorted((cat_dir / "deferred").glob("*.jsonl"))
    assert len(archives) == 3
    archive3 = [p for p in archives if p not in (archive1, archive2)][0]
    prov3 = json.loads(Path(str(archive3) + ".provenance.json").read_text(encoding="utf-8"))
    assert [h["archive_sha256"] for h in prov3["deferral_history"]] == [
        led1["archive_sha256"], prov2["archive_sha256"]]


def test_defer_state_known_but_viewless_records_zero_row_event(tmp_path):
    """The state-row edge (mirrors the retirement precedent): a dataset
    the category KNOWS but whose rows are no longer in the views is
    recorded anyway — rows_deferred 0/0 and an EMPTY (never missing)
    archive preserving exactly what the views no longer hold."""
    out_root = tmp_path / "out-known"
    db_path = tmp_path / "state-known.db"
    cfgp = _yaml(tmp_path, "known", out_root, db_path, ["physics"])
    (out_root / "physics").mkdir(parents=True)
    db = HarvesterStateDB(str(db_path))
    db.record_result("org/ghost", "physics", "downloads", "shaG", "2026-01-01", "HARVESTED")
    db.close()

    assert gh.run(_defer_argv(cfgp, "org/ghost", "physics")) == 0
    archive = _first_archive(out_root / "physics")
    assert archive.read_bytes() == b""
    db = HarvesterStateDB(str(db_path))
    try:
        entry = db.get_deferred_source("org/ghost", "physics")
    finally:
        db.close()
    assert entry["revision"] == "shaG"
    assert (entry["rows_deferred_train"], entry["rows_deferred_eval"]) == (0, 0)
    assert entry["archive_bytes"] == 0
    assert entry["archive_path"] == str(archive)


# ==================================================== 6. lock discipline


def test_defer_refuses_under_a_held_harvest_lock(tmp_path, capsys):
    """Criterion 6: a concurrent run holds the lockfile -> RUN_EXIT_LOCKED
    (2), one refusal line, NOTHING moved, no archive dir, no DB file."""
    out_root = tmp_path / "out-lock"
    db_path = tmp_path / "state-lock.db"
    cfgp = _yaml(tmp_path, "lock", out_root, db_path, ["physics"])
    cat_dir = out_root / "physics"
    cat_dir.mkdir(parents=True)
    blob = _line_bytes(_record("org/defer", "shaR", "d1")) + _line_bytes(_record("org/keep", "shaK", "k1"))
    (cat_dir / "train.jsonl").write_bytes(blob)
    lock_path = gh._run_lock_path({"state_db": str(db_path)})
    lock_path.parent.mkdir(parents=True, exist_ok=True)
    lock_path.write_text(json.dumps({"pid": 4242, "mode": "harvest"}), encoding="utf-8")

    assert gh.run(_defer_argv(cfgp, "org/defer", "physics")) == gh.RUN_EXIT_LOCKED
    out = capsys.readouterr().out
    assert "another harvester run holds the lock" in out and "pid 4242" in out
    assert (cat_dir / "train.jsonl").read_bytes() == blob
    assert not (cat_dir / "deferred").exists()
    assert not db_path.exists()

    lock_path.unlink()
    assert gh.run(_defer_argv(cfgp, "org/defer", "physics")) == 0
    assert not lock_path.exists()  # and releases its own lock after


def test_defer_lock_mode_is_defer_source(tmp_path, monkeypatch):
    """Criterion 6: the lever takes the lock under its OWN mode name."""
    out_root = tmp_path / "out-mode"
    db_path = tmp_path / "state-mode.db"
    cfgp = _yaml(tmp_path, "mode", out_root, db_path, ["physics"])
    (out_root / "physics").mkdir(parents=True)
    (out_root / "physics" / "train.jsonl").write_bytes(
        _line_bytes(_record("org/defer", "shaR", "d1")))
    modes: List[str] = []
    real = gh._acquire_run_lock

    def spy(path, mode):
        modes.append(mode)
        return real(path, mode)

    monkeypatch.setattr(gh, "_acquire_run_lock", spy)
    assert gh.run(_defer_argv(cfgp, "org/defer", "physics")) == 0
    assert modes == ["defer-source"]


def test_defer_is_offline_no_hub_client(tmp_path, monkeypatch):
    """Criterion 6 (offline): the deferral never constructs the Hub
    client (same guard shape as the retirement suite)."""
    monkeypatch.setattr(gh, "HfApi", lambda: pytest.fail("--defer-source must not build the Hub client"))
    out_root = tmp_path / "out-offline"
    db_path = tmp_path / "state-offline.db"
    cfgp = _yaml(tmp_path, "offline", out_root, db_path, ["physics"])
    (out_root / "physics").mkdir(parents=True)
    (out_root / "physics" / "train.jsonl").write_bytes(
        _line_bytes(_record("org/defer", "shaR", "d1")))
    assert gh.run(_defer_argv(cfgp, "org/defer", "physics")) == 0


# ==================================== 7. --duplicate-report ingestion


def test_duplicate_report_valid_block_stored_everywhere(tmp_path):
    """Criterion 7: a supplied DUP-CHECK-1 report's sources[ds] block is
    stored PARSED in the ledger and verbatim in the provenance."""
    out_root = tmp_path / "out-dup"
    db_path = tmp_path / "state-dup.db"
    cfgp = _yaml(tmp_path, "dup", out_root, db_path, ["physics"])
    cat_dir = out_root / "physics"
    cat_dir.mkdir(parents=True)
    (cat_dir / "train.jsonl").write_bytes(_line_bytes(_record("org/defer", "shaR", "d1")))
    rep_path = tmp_path / "dup_report.json"
    report = _dup_report(rep_path, "org/defer")
    block = report["sources"]["org/defer"]

    assert gh.run(_defer_argv(cfgp, "org/defer", "physics", dup=str(rep_path))) == 0
    db = HarvesterStateDB(str(db_path))
    try:
        entry = db.get_deferred_source("org/defer", "physics")
    finally:
        db.close()
    assert entry["duplicate_profile"] == block
    prov = json.loads(Path(str(_first_archive(cat_dir)) + ".provenance.json").read_text(encoding="utf-8"))
    assert prov["duplicate_profile"] == block
    assert "dup_report.json" in prov["duplicate_profile_note"]


def test_duplicate_report_absent_stores_null_with_note(tmp_path):
    """Criterion 7: no report -> duplicate_profile null (ledger AND
    provenance) with an explicit note; counts are never invented."""
    out_root = tmp_path / "out-dupnull"
    db_path = tmp_path / "state-dupnull.db"
    cfgp = _yaml(tmp_path, "dupnull", out_root, db_path, ["physics"])
    cat_dir = out_root / "physics"
    cat_dir.mkdir(parents=True)
    (cat_dir / "train.jsonl").write_bytes(_line_bytes(_record("org/defer", "shaR", "d1")))

    assert gh.run(_defer_argv(cfgp, "org/defer", "physics")) == 0
    db = HarvesterStateDB(str(db_path))
    try:
        entry = db.get_deferred_source("org/defer", "physics")
        raw = db.conn.execute(
            "SELECT duplicate_profile FROM deferred_sources").fetchone()[0]
    finally:
        db.close()
    assert entry["duplicate_profile"] is None
    assert raw is None  # the column literally holds NULL, not "null"
    prov = json.loads(Path(str(_first_archive(cat_dir)) + ".provenance.json").read_text(encoding="utf-8"))
    assert prov["duplicate_profile"] is None
    assert "not supplied" in prov["duplicate_profile_note"]


def test_duplicate_report_invalid_or_missing_source_fails_loud(tmp_path):
    """Criterion 7: unreadable file, non-JSON, wrong schema, wrong mode,
    no sources map, and a missing source block are ALL loud ValueErrors
    with nothing touched — views byte-identical, no deferred/, no DB
    file, no lock file (validation precedes the lock)."""
    out_root = tmp_path / "out-bad"
    db_path = tmp_path / "state-bad.db"
    cfgp = _yaml(tmp_path, "bad", out_root, db_path, ["physics"])
    cat_dir = out_root / "physics"
    cat_dir.mkdir(parents=True)
    blob = _line_bytes(_record("org/defer", "shaR", "d1"))
    (cat_dir / "train.jsonl").write_bytes(blob)
    (cat_dir / "eval.jsonl").write_bytes(b"")

    good = _dup_report(tmp_path / "good.json", "org/other")  # valid, lacks org/defer
    cases = {
        "missing.json": None,                       # file does not exist
        "garbage.json": "\x00 not json at all",     # invalid JSON
        "wrongschema.json": json.dumps({**good, "schema": 999}),
        "wrongmode.json": json.dumps({**good, "mode": "export-check"}),
        "nosources.json": json.dumps({"schema": good["schema"], "mode": "duplicate-report"}),
        "good.json": None,                          # valid report, lacks the source
    }
    for name, content in cases.items():
        if content is not None:
            (tmp_path / name).write_text(content, encoding="utf-8")
        with pytest.raises(ValueError):
            gh.run(_defer_argv(cfgp, "org/defer", "physics", dup=str(tmp_path / name)))
        assert (cat_dir / "train.jsonl").read_bytes() == blob
        assert not (cat_dir / "deferred").exists()
        assert not db_path.exists()
        assert not gh._run_lock_path({"state_db": str(db_path)}).exists()


def test_bare_duplicate_report_still_runs_the_audit(tmp_path):
    """nargs regression guard: the DEFER-UNVERIFIED-1 flag reshaping must
    not break the standalone DUP-CHECK-1 audit (bare flag, own report,
    no defer work)."""
    out_root = tmp_path / "out-dupaudit"
    db_path = tmp_path / "state-dupaudit.db"
    cfgp = _yaml(tmp_path, "dupaudit", out_root, db_path, ["physics"])
    cat_dir = out_root / "physics"
    cat_dir.mkdir(parents=True)
    (cat_dir / "train.jsonl").write_bytes(
        _line_bytes(_record("org/a", "shaA", "a1")) + _line_bytes(_record("org/b", "shaB", "b1")))
    assert gh.run(["--config", str(cfgp), "--duplicate-report"]) == 0
    report = json.loads((out_root / "duplicate_report.json").read_text(encoding="utf-8"))
    assert report["mode"] == "duplicate-report"
    assert set(report["sources"]) == {"org/a", "org/b"}
    assert not db_path.exists()  # the audit never opens the DB


# =========================================== category scope / display key


def test_defer_category_scope_and_sweep(tmp_path):
    """Criterion 1 scope: --category defers ONLY that category (the peer
    keeps its rows, no ledger row, no deferred dir); the bare sweep
    defers every category holding the dataset — one archive per category,
    one ledger row per (dataset, category)."""
    out_root = tmp_path / "out-scope"
    db_path = tmp_path / "state-scope.db"
    cfgp = _yaml(tmp_path, "scope", out_root, db_path, ["physics", "chemistry"])
    for cat in ("physics", "chemistry"):
        cat_dir = out_root / cat
        cat_dir.mkdir(parents=True)
        (cat_dir / "train.jsonl").write_bytes(
            _line_bytes(_record("org/defer", "shaR", f"{cat}1"))
            + _line_bytes(_record("org/keep", "shaK", "k1")))
        (cat_dir / "eval.jsonl").write_bytes(b"")

    assert gh.run(_defer_argv(cfgp, "org/defer", "physics")) == 0
    chem_train = (out_root / "chemistry" / "train.jsonl").read_bytes()
    assert chem_train == (
        _line_bytes(_record("org/defer", "shaR", "chemistry1"))
        + _line_bytes(_record("org/keep", "shaK", "k1")))
    assert not (out_root / "chemistry" / "deferred").exists()
    db = HarvesterStateDB(str(db_path))
    try:
        assert [r["category"] for r in db.list_deferred_sources()] == ["physics"]
        assert db.get_deferred_source("org/defer", "chemistry") is None
    finally:
        db.close()

    assert gh.run(_defer_argv(cfgp, "org/defer")) == 0  # sweep: no --category
    db = HarvesterStateDB(str(db_path))
    try:
        assert [r["category"] for r in db.list_deferred_sources()] == ["chemistry", "physics"]
    finally:
        db.close()
    assert (out_root / "chemistry" / "deferred").exists()
    assert (out_root / "chemistry" / "train.jsonl").read_bytes() == _line_bytes(
        _record("org/keep", "shaK", "k1"))


def test_defer_multi_revision_display_key(tmp_path):
    """The revision display key without a state row: the SORTED FIRST
    view-row sha, with the FULL sha set recorded in the provenance; both
    revisions' rows land in the one archive; runs with no sha field on
    any removed row fall back to the 'unknown' sentinel."""
    out_root = tmp_path / "out-multi"
    db_path = tmp_path / "state-multi.db"
    cfgp = _yaml(tmp_path, "multi", out_root, db_path, ["physics", "chemistry"])
    phy = out_root / "physics"
    phy.mkdir(parents=True)
    line_b = _line_bytes(_record("org/defer", "shaB", "b1"))       # file order B first
    line_a = _line_bytes(_record("org/defer", "shaA", "a1"), "\r\n")
    (phy / "train.jsonl").write_bytes(line_b + line_a)
    (phy / "eval.jsonl").write_bytes(b"")
    chem = out_root / "chemistry"
    chem.mkdir(parents=True)
    (chem / "train.jsonl").write_bytes(_line_bytes({"source_dataset": "org/nosha", "full_code": "x"}))
    (chem / "eval.jsonl").write_bytes(b"")

    assert gh.run(_defer_argv(cfgp, "org/defer")) == 0
    prov = json.loads(Path(str(_first_archive(phy)) + ".provenance.json").read_text(encoding="utf-8"))
    assert prov["revision"] == "shaA"  # sorted first, not file order
    assert prov["view_revisions"] == ["shaA", "shaB"]
    assert prov["revision_evidence"] == "view_rows"
    assert _first_archive(phy).read_bytes() == line_b + line_a

    assert gh.run(_defer_argv(cfgp, "org/nosha", "chemistry")) == 0
    prov2 = json.loads(Path(str(_first_archive(chem)) + ".provenance.json").read_text(encoding="utf-8"))
    assert prov2["revision"] == "unknown"  # the documented sentinel
    assert prov2["view_revisions"] == []
    assert prov2["revision_evidence"] == "none"


# ================== 8. crash window: HARDEN-2 archive-first order + recovery
# (HARDEN-2: the shipped order is archive blob + provenance sidecar
# FIRST, then the atomic view rewrites, then the deferred_sources ledger
# row — pinned here together with BOTH crash windows: A (crash at the
# view rewrite, archive durable) completes by plain re-run with a
# documented duplicate archive; B (crash at the ledger, views stripped)
# is recovered automatically from the orphan provenance. The
# DEFER-UNVERIFIED-1 iteration-2 pins of the OLD views-first order are
# superseded by this test; qa_qc/reports/DEFER-UNVERIFIED-1_iter1_qa_
# probe.py keeps them as a pre-HARDEN-2 historical artifact.)


def test_defer_crash_window_write_order_and_staging_recovery(tmp_path, capsys, monkeypatch):
    """HARDEN-2 criteria 1-3: pins the TRUE write order and both crash
    windows. Phase 0 — a clean deferral records archive + views + ledger
    together (against 941b520 this is the line that fails first:
    ``error: unrecognized arguments: --defer-source``). Phase 1 —
    call-order spies prove the archive blob and provenance sidecar are
    durable BEFORE any view rewrite and the ledger row lands LAST, in
    the exact sequence (no-match views are never rewritten). Phase 2 —
    CRASH WINDOW A: a simulated crash at the view rewrite, after the
    archive + provenance landed; the views still hold the rows, the
    evidence is already durable, no ledger row — and the plain RE-RUN
    completes the strip and records the event (duplicate archive
    allowed, both copies hold the rows, the ledger points at the
    COMPLETING archive). Phase 3 — CRASH WINDOW B: a crash at the
    ledger write after the strip; views are stripped, archive +
    provenance stand, no ledger row. Phase 4 — the re-run detects the
    orphan provenance and re-records the ledger FROM IT (every field
    equal to the sidecar, no second archive, staging untouched); the
    recovery is idempotent — a further call is the normal no-op."""
    out_root = tmp_path / "out-crash"
    db_path = tmp_path / "state-crash.db"
    cfgp = _yaml(tmp_path, "crash", out_root, db_path, ["physics", "chemistry"])
    phy = out_root / "physics"
    phy.mkdir(parents=True)
    chem = out_root / "chemistry"
    chem.mkdir(parents=True)

    gone_line = _line_bytes(_record("org/defer", "shaR", "d1"), "\r\n")
    crash_recs = [_record("org/crash", "shaC", "c1"), _record("org/crash", "shaC", "c2")]
    staged_blob = b"".join(_line_bytes(r) for r in crash_recs)  # what staging holds
    keep_line = _line_bytes(_record("org/keep", "shaK", "k1"))
    (phy / "train.jsonl").write_bytes(gone_line + staged_blob + keep_line)
    (phy / "eval.jsonl").write_bytes(b"")
    staging_path = gh._corpus_staging_path(phy, "org/crash", "shaC")
    staging_path.parent.mkdir(parents=True, exist_ok=True)
    staging_path.write_bytes(staged_blob)

    # --- phase 0: the clean event (no crash) writes archive + views + ledger
    assert gh.run(_defer_argv(cfgp, "org/defer", "physics")) == 0
    assert (phy / "train.jsonl").read_bytes() == staged_blob + keep_line
    clean_archives = sorted((phy / "deferred").glob("org_defer*.jsonl"))
    assert len(clean_archives) == 1  # the archive + sidecar stand together
    assert Path(str(clean_archives[0]) + ".provenance.json").exists()

    # --- phase 1: ORDER spy — archive blob + provenance sidecar strictly
    # precede every view rewrite; the deferred_sources row is LAST
    order: List[str] = []
    real_blob = gh._atomic_write_blob
    real_json = gh._atomic_write_json
    real_set = gh.HarvesterStateDB.set_deferred_source
    chem_deferred = chem / "deferred"

    def spy_blob(path, blob):
        if path.parent == chem_deferred:
            order.append("archive-blob")
        elif path.name in ("train.jsonl", "eval.jsonl"):
            order.append(f"view-rewrite:{path.name}")
        else:
            order.append(f"blob-other:{path.name}")
        return real_blob(path, blob)

    def spy_json(path, payload):
        order.append("provenance" if path.parent == chem_deferred else f"json-other:{path.name}")
        return real_json(path, payload)

    def spy_set(self, *a, **k):
        order.append("ledger")
        return real_set(self, *a, **k)

    (chem / "train.jsonl").write_bytes(
        _line_bytes(_record("org/order", "shaO", "o1"))
        + _line_bytes(_record("org/keep", "shaK", "k2"), "\r\n"))
    (chem / "eval.jsonl").write_bytes(b"")
    monkeypatch.setattr(gh, "_atomic_write_blob", spy_blob)
    monkeypatch.setattr(gh, "_atomic_write_json", spy_json)
    monkeypatch.setattr(gh.HarvesterStateDB, "set_deferred_source", spy_set)
    try:
        assert gh.run(_defer_argv(cfgp, "org/order", "chemistry")) == 0
    finally:
        monkeypatch.setattr(gh, "_atomic_write_blob", real_blob)
        monkeypatch.setattr(gh, "_atomic_write_json", real_json)
        monkeypatch.setattr(gh.HarvesterStateDB, "set_deferred_source", real_set)
    # the eval view holds no rows of the dataset: NEVER rewritten (the
    # exact durable sequence of the module block comment's CRASH WINDOW
    # paragraph — plan (read-only) -> archive+provenance -> views -> ledger)
    assert order == ["archive-blob", "provenance", "view-rewrite:train.jsonl", "ledger"], order

    # --- phase 2: CRASH WINDOW A — crash AT THE VIEW REWRITE, after the
    # archive + provenance landed
    views_before = (phy / "train.jsonl").read_bytes()
    assert views_before == staged_blob + keep_line  # phase 0 stripped org/defer

    def crash_views(path, blob):
        if path.name in ("train.jsonl", "eval.jsonl"):
            raise OSError("simulated crash at the view rewrite")
        return real_blob(path, blob)

    monkeypatch.setattr(gh, "_atomic_write_blob", crash_views)
    try:
        with pytest.raises(OSError, match="simulated crash at the view rewrite"):
            gh.run(_defer_argv(cfgp, "org/crash", "physics"))
    finally:
        monkeypatch.setattr(gh, "_atomic_write_blob", real_blob)
    # the rows are STILL IN the views (the rewrite never landed)...
    assert (phy / "train.jsonl").read_bytes() == views_before
    assert (phy / "eval.jsonl").read_bytes() == b""
    # ...but the preserved evidence is already durable: archive + sidecar.
    window_a = sorted((phy / "deferred").glob("org_crash*.jsonl"))
    assert len(window_a) == 1
    assert Path(str(window_a[0]) + ".provenance.json").exists()
    assert window_a[0].read_bytes() == staged_blob  # rows preserved BEFORE the strip
    db = HarvesterStateDB(str(db_path))
    try:
        assert db.get_deferred_source("org/crash", "physics") is None  # ledger LAST: not written
        assert db.dataset_row("org/crash", "physics") is None  # state-row-less target
    finally:
        db.close()
    assert staging_path.read_bytes() == staged_blob

    capsys.readouterr()
    assert gh.run(_defer_argv(cfgp, "org/crash", "physics")) == 0  # plain re-run completes
    assert "DEFERRED org/crash" in capsys.readouterr().out
    # the strip finished, the event recorded — NO row loss
    assert (phy / "train.jsonl").read_bytes() == keep_line
    assert (phy / "eval.jsonl").read_bytes() == b""
    # the duplicate archive is allowed and additive: BOTH copies stand,
    # each holding every removed row byte-exact (the crashed run's
    # archive was written from the same read-only plan)
    archives_a = sorted((phy / "deferred").glob("org_crash*.jsonl"))
    assert len(archives_a) == 2
    for arc in archives_a:
        assert arc.read_bytes() == staged_blob
        assert Path(str(arc) + ".provenance.json").exists()
    db = HarvesterStateDB(str(db_path))
    try:
        entry_a = db.get_deferred_source("org/crash", "physics")
    finally:
        db.close()
    assert entry_a is not None
    assert Path(entry_a["archive_path"]).exists()
    # the ledger points at the COMPLETING event's archive (the re-run's,
    # not the crashed run's), holding the rows byte-exact
    assert Path(entry_a["archive_path"]) not in window_a
    assert Path(entry_a["archive_path"]).read_bytes() == staged_blob
    assert entry_a["archive_sha256"] == gh._file_sha256(Path(entry_a["archive_path"]))
    assert (entry_a["rows_deferred_train"], entry_a["rows_deferred_eval"]) == (2, 0)
    assert entry_a["revision"] == "shaC"
    # the sidecar's line map is the read-only plan's own bookkeeping
    prov_a = json.loads(
        Path(str(entry_a["archive_path"]) + ".provenance.json").read_text(encoding="utf-8"))
    assert prov_a["removed_lines"] == [
        {"view": "train.jsonl", "line": 1}, {"view": "train.jsonl", "line": 2}]

    # --- phase 3: CRASH WINDOW B — crash at the LEDGER write, after the
    # strip; the archive + provenance stand, the views lost the rows
    lost_t = _line_bytes(_record("org/lost", "shaL", "l1"))
    lost_e = _line_bytes(_record("org/lost", "shaL", "l2"), "\r\n")
    (phy / "train.jsonl").write_bytes(lost_t + keep_line)
    (phy / "eval.jsonl").write_bytes(lost_e)

    def boom_ledger(self, *a, **k):
        raise RuntimeError("simulated crash at the deferred_sources write")

    monkeypatch.setattr(gh.HarvesterStateDB, "set_deferred_source", boom_ledger)
    try:
        with pytest.raises(RuntimeError, match="simulated crash at the deferred_sources"):
            gh.run(_defer_argv(cfgp, "org/lost", "physics"))
    finally:
        monkeypatch.setattr(gh.HarvesterStateDB, "set_deferred_source", real_set)
    # views stripped, evidence durable, NO ledger row
    assert (phy / "train.jsonl").read_bytes() == keep_line
    assert (phy / "eval.jsonl").read_bytes() == b""
    window_b = sorted((phy / "deferred").glob("org_lost*.jsonl"))
    assert len(window_b) == 1
    sidecar_b = Path(str(window_b[0]) + ".provenance.json")
    assert sidecar_b.exists()
    assert window_b[0].read_bytes() == lost_t + lost_e  # train then eval
    prov_b = json.loads(sidecar_b.read_text(encoding="utf-8"))
    assert (prov_b["rows_deferred_train"], prov_b["rows_deferred_eval"]) == (1, 1)
    assert prov_b["removed_lines"] == [
        {"view": "train.jsonl", "line": 1}, {"view": "eval.jsonl", "line": 1}]
    db = HarvesterStateDB(str(db_path))
    try:
        assert db.get_deferred_source("org/lost", "physics") is None
    finally:
        db.close()
    assert staging_path.read_bytes() == staged_blob

    # --- phase 4: the re-run recovers the ledger FROM the orphan provenance
    listing_before = sorted(p.name for p in (phy / "deferred").iterdir())
    capsys.readouterr()
    assert gh.run(_defer_argv(cfgp, "org/lost", "physics")) == 0
    out = capsys.readouterr().out
    assert "RECOVERED DEFER org/lost" in out
    # NO second archive was required: the deferred/ listing is unchanged
    assert sorted(p.name for p in (phy / "deferred").iterdir()) == listing_before
    # and the views were not touched again
    assert (phy / "train.jsonl").read_bytes() == keep_line
    assert (phy / "eval.jsonl").read_bytes() == b""
    prov = json.loads(sidecar_b.read_text(encoding="utf-8"))
    db = HarvesterStateDB(str(db_path))
    try:
        entry = db.get_deferred_source("org/lost", "physics")
    finally:
        db.close()
    assert entry is not None  # the event is complete again
    # EVERY ledger field equals the sidecar's — nothing invented
    assert entry["dataset_id"] == "org/lost" and entry["category"] == "physics"
    assert entry["revision"] == prov["revision"] == "shaL"
    assert entry["archive_path"] == prov["archive_path"] == str(window_b[0])
    assert entry["archive_sha256"] == prov["archive_sha256"]
    assert entry["archive_bytes"] == prov["archive_bytes"] == window_b[0].stat().st_size
    assert (entry["rows_deferred_train"], entry["rows_deferred_eval"]) == (
        prov["rows_deferred_train"], prov["rows_deferred_eval"]) == (1, 1)
    assert entry["deferred_by"] == prov["deferred_by"] == BY
    assert entry["note"] == prov["note"] == NOTE
    assert entry["deferred_at"] == prov["deferred_at"]  # the ORIGINAL event's UTC
    assert entry["status"] == prov["status"] == "pending-verification"
    assert entry["duplicate_profile"] == prov["duplicate_profile"] is None

    # the recovery is idempotent: a further call is the normal no-op
    capsys.readouterr()
    assert gh.run(_defer_argv(cfgp, "org/lost", "physics")) == 0
    assert "already deferred" in capsys.readouterr().out
    assert sorted(p.name for p in (phy / "deferred").iterdir()) == listing_before
    db = HarvesterStateDB(str(db_path))
    try:
        assert db.get_deferred_source("org/lost", "physics") == entry
        assert db.conn.execute(
            "SELECT count(*) FROM deferred_sources WHERE dataset_id='org/lost'"
        ).fetchone()[0] == 1
    finally:
        db.close()


def test_plan_dataset_view_strip_is_read_only_and_strip_reuses_it(tmp_path):
    """HARDEN-2 criterion 1 plumbing: _plan_dataset_view_strip produces
    the counts, shas, removed segments AND the survivor bytes WITHOUT
    writing a single byte (no rewrite, no .tmp); _strip_dataset_view_rows
    (the retirement lever's core) reuses the planner and writes exactly
    the planned survivors — the audited byte behaviour is unchanged."""
    root = tmp_path / "phys"
    root.mkdir()
    k1 = _line_bytes(_record("org/keep", "shaK", "k1"))
    g1 = _line_bytes(_record("org/defer", "shaR", "d1"), "\r\n")
    g2 = _line_bytes(_record("org/defer", "shaOLD", "d2"), "")  # unterminated tail
    train = root / "train.jsonl"
    train.write_bytes(k1 + g1 + k1 + g2)

    removed, shas, segments, survivors = gh._plan_dataset_view_strip(train, "org/defer")
    assert (removed, shas) == (2, ["shaR", "shaOLD"])
    assert segments == [(2, g1), (4, g2)]
    assert survivors == k1 + k1  # the exact bytes the rewrite would write
    # READ-ONLY: the file is byte-identical and no .tmp sibling appeared
    assert train.read_bytes() == k1 + g1 + k1 + g2
    assert not list(root.glob("*.tmp"))

    # the strip wrapper writes exactly the planned survivors
    out = gh._strip_dataset_view_rows(train, "org/defer")
    assert out == (2, ["shaR", "shaOLD"], segments)
    assert train.read_bytes() == survivors

    # nothing to remove / missing file: (0, [], [], None) WITHOUT a rewrite
    before = train.read_bytes()
    assert gh._plan_dataset_view_strip(train, "org/absent") == (0, [], [], None)
    assert train.read_bytes() == before
    assert gh._plan_dataset_view_strip(root / "nope.jsonl", "org/defer") == (0, [], [], None)
    assert gh._strip_dataset_view_rows(root / "nope.jsonl", "org/defer") == (0, [], [])


def test_defer_crash_b_state_known_recovers_from_orphan(tmp_path, capsys, monkeypatch):
    """Recovery precedence: with a STATE ROW present and the views
    already stripped (crash B), the re-run must recover the ledger from
    the orphan provenance — the original counts, revision and UTC stand
    — instead of inventing a misleading 0/0 zero-row event."""
    out_root = tmp_path / "out-crash-known"
    db_path = tmp_path / "state-crash-known.db"
    cfgp = _yaml(tmp_path, "crashknown", out_root, db_path, ["physics"])
    cat_dir = out_root / "physics"
    cat_dir.mkdir(parents=True)
    db = HarvesterStateDB(str(db_path))
    db.record_result("org/known", "physics", "downloads", "shaG", "2026-01-01", "HARVESTED")
    db.close()
    rows = b"".join(_line_bytes(_record("org/known", "shaG", f"n{i}")) for i in (1, 2))
    (cat_dir / "train.jsonl").write_bytes(rows)
    (cat_dir / "eval.jsonl").write_bytes(b"")

    real_set = gh.HarvesterStateDB.set_deferred_source

    def boom_ledger(self, *a, **k):
        raise RuntimeError("simulated crash at the deferred_sources write")

    monkeypatch.setattr(gh.HarvesterStateDB, "set_deferred_source", boom_ledger)
    try:
        with pytest.raises(RuntimeError, match="simulated crash"):
            gh.run(_defer_argv(cfgp, "org/known", "physics"))
    finally:
        monkeypatch.setattr(gh.HarvesterStateDB, "set_deferred_source", real_set)
    assert (cat_dir / "train.jsonl").read_bytes() == b""
    db = HarvesterStateDB(str(db_path))
    try:
        assert db.get_deferred_source("org/known", "physics") is None
    finally:
        db.close()

    capsys.readouterr()
    assert gh.run(_defer_argv(cfgp, "org/known", "physics")) == 0
    assert "RECOVERED DEFER org/known" in capsys.readouterr().out
    db = HarvesterStateDB(str(db_path))
    try:
        entry = db.get_deferred_source("org/known", "physics")
    finally:
        db.close()
    assert entry is not None
    # the ORIGINAL event's evidence — not a fabricated 0/0 row
    assert (entry["rows_deferred_train"], entry["rows_deferred_eval"]) == (2, 0)
    assert entry["revision"] == "shaG"
    assert entry["archive_bytes"] == len(rows)
    assert Path(entry["archive_path"]).read_bytes() == rows
    archives = sorted((cat_dir / "deferred").glob("*.jsonl"))
    assert len(archives) == 1  # recovery required no second archive


def test_defer_orphan_recovery_refuses_malformed_sidecar(tmp_path, capsys):
    """HARDEN-2 recovery honesty: an orphan provenance whose evidence is
    incomplete or malformed is REFUSED with a loud warning — no ledger
    row is invented from defective evidence and the historic skip
    stands; repairing the sidecar makes the same re-run recover."""
    out_root = tmp_path / "out-malformed"
    db_path = tmp_path / "state-malformed.db"
    cfgp = _yaml(tmp_path, "malformed", out_root, db_path, ["physics"])
    cat_dir = out_root / "physics"
    deferred = cat_dir / "deferred"
    deferred.mkdir(parents=True)
    rows = _line_bytes(_record("org/broken", "shaB", "b1"))
    archive = deferred / "org_broken__0000000000@shaB__20261205T000000000000Z.jsonl"
    archive.write_bytes(rows)
    broken = {
        "schema": gh.DEFER_PROVENANCE_SCHEMA,
        "dataset_id": "org/broken", "category": "physics",
        "revision": "shaB", "rows_deferred_train": 1, "rows_deferred_eval": 0,
        "archive_path": str(archive), "archive_sha256": "not-a-valid-sha",
        "archive_bytes": len(rows), "duplicate_profile": None,
        "deferred_by": BY, "note": NOTE,
        "deferred_at": "2026-12-05T00:00:00+00:00", "status": "pending-verification",
    }
    sidecar = Path(str(archive) + ".provenance.json")
    sidecar.write_text(json.dumps(broken), encoding="utf-8")
    (cat_dir / "train.jsonl").write_bytes(b"")  # the strip already landed
    (cat_dir / "eval.jsonl").write_bytes(b"")

    assert gh.run(_defer_argv(cfgp, "org/broken", "physics")) == 0
    out = capsys.readouterr().out
    assert "malformed, incomplete, or their archive is gone" in out
    assert "nothing to defer" in out  # the historic skip stands
    db = HarvesterStateDB(str(db_path))
    try:
        assert db.get_deferred_source("org/broken", "physics") is None
    finally:
        db.close()

    # repaired evidence recovers on the next re-run — still no new archive
    broken["archive_sha256"] = gh._file_sha256(archive)
    sidecar.write_text(json.dumps(broken), encoding="utf-8")
    capsys.readouterr()
    assert gh.run(_defer_argv(cfgp, "org/broken", "physics")) == 0
    assert "RECOVERED DEFER org/broken" in capsys.readouterr().out
    db = HarvesterStateDB(str(db_path))
    try:
        entry = db.get_deferred_source("org/broken", "physics")
    finally:
        db.close()
    assert entry is not None and entry["archive_sha256"] == broken["archive_sha256"]
    assert sorted((deferred).glob("*.jsonl")) == [archive]
