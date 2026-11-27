"""Regression tests for remediation R-2 (versioned outputs + compaction).

Covers AUDIT_REPORT finding C-2 (probe P7) plus the R-4 auditor's binding
handoff. Design under test:

- Staging: per-(dataset, sha) files under <out>/<category>/staging/ (with a
  parallel quarantine/ subdirectory) are the source of truth; every record
  carries a non-empty `sha` (sentinel "unknown" only when the Hub genuinely
  provides none) and `harvested_at` (UTC ISO).
- Compaction: train/eval/quarantine.jsonl are atomic materializations of the
  staging set (content-hash dedup is physically guaranteed; split sides come
  from content_index claims, which are never rebuilt). Compaction runs at
  category start AND end, so files are current when harvest_category returns
  and crashed prior runs self-heal.
- Purge: re-harvest at a new sha deletes the dataset's superseded staging
  (corpus + quarantine) — zero stale-version rows can materialize.
- Self-presence rewrite: content present in both versions survives a version
  bump exactly once (never presence-skipped into oblivion).
- Stage-then-claim: presence rows only exist after the backing staging file
  is durably written; compaction rebuilds the presence ledger from staging,
  repairing phantom rows.
- Legacy migration: append-era trees (records lacking `sha`, possibly with
  duplicate lines) are ingested into staging, content-deduped, and
  compacted; PRAGMA user_version gates the R-4 backfill to one-shot.

No network access: ask_gemma_schema_map is monkeypatched; the `datasets`
package is never imported.
"""

import hashlib
import json
import os
import sqlite3
import sys
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Dict, List, Optional

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import gemma_dataset_harvester as gh
from gemma_dataset_harvester import SCHEMA_VERSION, HarvesterStateDB, harvest_category


QA_MAP = {  # non-raw paired Q&A schema: header/target columns, no AST slicing
    "accept": True,
    "reason": "instruction/code pairs",
    "header_col": "prompt",
    "target_col": "solution",
    "test_col": None,
    "is_raw_code_file": False,
}

# NOTE: no trailing newline — normalize_row strips row targets, so these
# constants must equal the exact `full_code` that reaches staging.
CODE_A = 'def add(a: int, b: int) -> int:\n    """Add."""\n    return a + b'
CODE_B = 'def sub(a: int, b: int) -> int:\n    """Sub."""\n    return a - b'
CODE_C = 'def mul(a: int, b: int) -> int:\n    """Mul."""\n    return a * b'
CODE_D = 'def div(a: int, b: int) -> int:\n    """Div."""\n    return a // b'
CODE_E = 'def neg(a: int) -> int:\n    """Neg."""\n    return -a'
CODE_F = 'def pos(a: int) -> int:\n    """Pos."""\n    return +a'
CODE_V1 = 'def area(r):\n    """Circle area v1."""\n    import math\n    return math.pi * r * r'
CODE_V2 = 'def area(r):\n    """Circle area v2."""\n    import math\n    return math.tau * r * r / 2'
STALE_CODE = "def legacy(df):\n    return list(df.iteritems())\n"[:-1]


def _sha(code: str) -> str:
    return hashlib.sha256(code.encode("utf-8")).hexdigest()


@dataclass
class _DS:
    id: str
    sha: Optional[str]
    last_modified: str
    gated: bool = False


class _API:
    def __init__(self, items: List[_DS]):
        self.items = items

    def list_datasets(self, search: Any = None, sort: Any = None, limit: Any = None) -> List[_DS]:
        return self.items if sort == "downloads" else []


def _cfg(tmp_path: Path, tag: str, ratio: float = 0.25) -> Dict[str, Any]:
    return {
        "top_k": 5,
        "max_samples_per_dataset": 50,
        "eval_holdout_ratio": ratio,
        "output_dir": str(tmp_path / f"out-{tag}"),
        "local_llm": {"model": "gemma3:12b", "base_url": "http://127.0.0.1:9/v1", "api_key": "local"},
    }


def _db(tmp_path: Path, tag: str) -> HarvesterStateDB:
    return HarvesterStateDB(str(tmp_path / f"state-{tag}.db"))


def _rows(*codes: str) -> List[Dict[str, Any]]:
    return [{"prompt": f"implement {i}", "solution": code} for i, code in enumerate(codes)]


def _run(
    cfg: Dict[str, Any],
    db: HarvesterStateDB,
    category: str,
    streams: Dict[str, List[Dict[str, Any]]],
    items: Optional[List[_DS]] = None,
) -> Dict[str, Any]:
    """Harvests one category over a {dataset_id: rows} mock catalog."""
    if items is None:
        items = [_DS(ds_id, "sha1", "2026-01-01") for ds_id in streams]
    api = _API(items)

    def loader(ds_id: str, split: str = "train", streaming: bool = True):
        return iter(list(streams[ds_id]))

    return harvest_category(
        category,
        {"search_query": "q", "modality": "text"},
        cfg,
        api,
        db,
        dataset_loader=loader,
    )


def _records(out_dir: Path) -> List[Dict[str, Any]]:
    """All records written to train.jsonl + eval.jsonl under a category dir."""
    records: List[Dict[str, Any]] = []
    for name in ("train.jsonl", "eval.jsonl"):
        path = out_dir / name
        if path.exists():
            records += [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines() if line]
    return records


def _all_records(out_dir: Path) -> List[Dict[str, Any]]:
    """All records in train + eval + quarantine (every materialized record)."""
    records = _records(out_dir)
    quar = out_dir / "quarantine.jsonl"
    if quar.exists():
        records += [json.loads(line) for line in quar.read_text(encoding="utf-8").splitlines() if line]
    return records


def _staging_names(out_dir: Path, quarantine: bool = False) -> List[str]:
    sub = out_dir / "staging" / "quarantine" if quarantine else out_dir / "staging"
    return sorted(p.name for p in sub.glob("*.jsonl")) if sub.exists() else []


def _stem(ds_id: str) -> str:
    """Injective staging stem (R-2 iteration 2, QAQC F-1)."""
    return gh._staging_stem(ds_id)


def _codes(records: List[Dict[str, Any]]) -> List[str]:
    return [r["full_code"] for r in records]


def _code_side(out_dir: Path, code: str) -> Optional[str]:
    """Which materialized split file holds `code` (train/eval), or None."""
    for side in ("train", "eval"):
        path = out_dir / f"{side}.jsonl"
        if path.exists():
            for line in path.read_text(encoding="utf-8").splitlines():
                if line and json.loads(line)["full_code"] == code:
                    return side
    return None


def _patch_qa(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(gh, "ask_gemma_schema_map", lambda **kwargs: dict(QA_MAP))


# ------------------------------------------------- (a) P7 scenario regression


def test_reharvest_after_sha_change_leaves_zero_stale_rows(tmp_path, monkeypatch):
    _patch_qa(monkeypatch)
    db = _db(tmp_path, "p7")
    cfg = _cfg(tmp_path, "p7")
    out = tmp_path / "out-p7" / "python"
    streams_v1 = {"org/geom": _rows(CODE_V1)}
    streams_v2 = {"org/geom": _rows(CODE_V2)}

    _run(cfg, db, "python", streams_v1, items=[_DS("org/geom", "sha1", "2026-01-01")])
    _run(cfg, db, "python", streams_v2, items=[_DS("org/geom", "sha2", "2026-02-01")])

    records = _records(out)
    assert len(records) == 1  # only the v2 record survives the version bump
    stale = [r for r in records if "v1" in r["full_code"]]
    assert stale == []  # zero stale-v1 rows (probe P7's core defect)
    assert records[0]["full_code"] == CODE_V2
    # every materialized record carries a non-empty sha + harvested_at
    for rec in _all_records(out):
        assert rec.get("sha")
        assert rec.get("harvested_at")
    assert records[0]["sha"] == "sha2"
    db.close()


def test_every_record_carries_sha_and_harvested_at(tmp_path, monkeypatch):
    """Multiple datasets, train+eval+quarantine: no record lacks versioning."""
    _patch_qa(monkeypatch)
    db = _db(tmp_path, "fields")
    cfg = _cfg(tmp_path, "fields", ratio=0.5)
    streams = {
        "org/fresh": _rows(CODE_A, CODE_B, CODE_C, CODE_D),
        "org/stale": [{"prompt": "stale helper", "solution": STALE_CODE}],
    }
    _run(cfg, db, "python", streams)
    all_recs = _all_records(tmp_path / "out-fields" / "python")
    assert len(all_recs) >= 5
    for rec in all_recs:
        assert isinstance(rec.get("sha"), str) and rec["sha"]
        assert isinstance(rec.get("harvested_at"), str) and rec["harvested_at"]
    db.close()


def test_sha_sentinel_when_upstream_sha_is_absent(tmp_path, monkeypatch):
    """Documented sentinel: genuinely absent sha -> "unknown", never empty."""
    _patch_qa(monkeypatch)
    db = _db(tmp_path, "sentinel")
    out = tmp_path / "out-sentinel" / "python"
    _run(_cfg(tmp_path, "sentinel"), db, "python", {"org/nosha": _rows(CODE_A)},
         items=[_DS("org/nosha", None, "2026-01-01")])

    records = _records(out)
    assert len(records) == 1
    assert records[0]["sha"] == gh._SHA_SENTINEL == "unknown"
    assert _staging_names(out) == [f"{_stem('org/nosha')}@unknown.jsonl"]
    db.close()


def test_dataset_id_sanitized_deterministically_in_staging_paths(tmp_path, monkeypatch):
    _patch_qa(monkeypatch)
    weird_id = 'org/a:b\\c*d?"e|f<g>h'  # Windows-hostile + path separators
    db = _db(tmp_path, "sanitize")
    out = tmp_path / "out-sanitize" / "python"
    _run(_cfg(tmp_path, "sanitize"), db, "python", {weird_id: _rows(CODE_A)},
         items=[_DS(weird_id, "sha1", "2026-01-01")])

    expected_stem = _stem(weird_id)
    assert "@" not in expected_stem and "/" not in expected_stem
    assert _staging_names(out) == [f"{expected_stem}@sha1.jsonl"]
    assert len(_records(out)) == 1
    # the sanitized prefix alone is not injective — the stem is
    assert gh._sanitize_dataset_id(weird_id) in expected_stem
    # the sanitized prefix is purge-keyed: a version bump removes the old file
    _run(_cfg(tmp_path, "sanitize"), db, "python", {weird_id: _rows(CODE_B)},
         items=[_DS(weird_id, "sha2", "2026-02-01")])
    assert _staging_names(out) == [f"{expected_stem}@sha2.jsonl"]
    assert _codes(_records(out)) == [CODE_B]
    db.close()


# ------------- QAQC iteration-2 F-1: colliding sanitized ids must stay disjoint


def test_colliding_sanitized_ids_never_purge_each_other(tmp_path, monkeypatch):
    """QAQC F-1 regression: "org_a/model" and "org/a_model" sanitize to the
    same prefix ("org_a_model"); the injective stem keeps their staging
    disjoint so one dataset's superseded-staging purge can never delete the
    OTHER dataset's current staging (silent, permanent corpus loss)."""
    _patch_qa(monkeypatch)
    id_a, id_b = "org_a/model", "org/a_model"
    # the prefix collides; the stem never does
    assert gh._sanitize_dataset_id(id_a) == gh._sanitize_dataset_id(id_b) == "org_a_model"
    assert _stem(id_a) != _stem(id_b)

    db = _db(tmp_path, "collision")
    cfg = _cfg(tmp_path, "collision")
    out = tmp_path / "out-collision" / "python"

    # run 1: both colliding-prefix datasets, different shas, one category
    streams = {id_a: _rows(CODE_A), id_b: _rows(CODE_B)}
    _run(cfg, db, "python", streams,
         items=[_DS(id_a, "shaA", "2026-01-01"), _DS(id_b, "shaB", "2026-01-01")])
    assert _staging_names(out) == [f"{_stem(id_a)}@shaA.jsonl", f"{_stem(id_b)}@shaB.jsonl"]
    assert sorted(_codes(_records(out))) == sorted([CODE_A, CODE_B])
    for ds_id, code in ((id_a, CODE_A), (id_b, CODE_B)):
        row = db.dataset_row(ds_id, "python")
        assert (row["status"], row["records_saved"]) == ("HARVESTED", 1)
        assert _code_side(out, code) is not None

    # run 2: A sha-bumped with new content; B unchanged -> skipped by needs_harvest
    code_a2 = CODE_A + "\n# v2"
    streams = {id_a: _rows(code_a2), id_b: _rows(CODE_B)}
    res2 = _run(cfg, db, "python", streams,
                items=[_DS(id_a, "shaA2", "2026-02-01"), _DS(id_b, "shaB", "2026-01-01")])
    assert res2["datasets_skipped"] == 1

    # B's staging and content SURVIVE A's purge: only A's own file was replaced
    assert _staging_names(out) == [f"{_stem(id_a)}@shaA2.jsonl", f"{_stem(id_b)}@shaB.jsonl"]
    assert sorted(_codes(_records(out))) == sorted([code_a2, CODE_B])
    # B stays HARVESTED at its sha, needs_harvest False, records_saved == corpus presence
    assert db.needs_harvest(id_b, "python", "shaB", "2026-01-01") is False
    row_b = db.dataset_row(id_b, "python")
    assert (row_b["status"], row_b["sha"], row_b["records_saved"]) == ("HARVESTED", "shaB", 1)
    assert _code_side(out, CODE_B) is not None
    db.close()


# --------------------------- (b) unchanged content survives re-harvest (the trap)


def test_unchanged_content_survives_version_bump_exactly_once(tmp_path, monkeypatch):
    """Content present in BOTH versions must stay in the corpus exactly once
    (presence-skip must not delete it when its owner's staging is purged),
    and records_saved stays idempotent per the R-4-ratified semantics."""
    _patch_qa(monkeypatch)
    db = _db(tmp_path, "survive")
    cfg = _cfg(tmp_path, "survive")
    out = tmp_path / "out-survive" / "python"

    _run(cfg, db, "python", {"org/ds": _rows(CODE_A, CODE_B)}, items=[_DS("org/ds", "sha1", "2026-01-01")])
    # v2 keeps A, drops B, adds C
    res2 = _run(cfg, db, "python", {"org/ds": _rows(CODE_A, CODE_C)},
                items=[_DS("org/ds", "sha2", "2026-02-01")])

    assert sorted(_codes(_records(out))) == sorted([CODE_A, CODE_C])  # A once, C once, B gone
    assert _codes(_records(out)).count(CODE_A) == 1
    # A was idempotently re-staged (duplicate skip, not a new corpus row);
    # C is the only new row of this run
    assert res2["duplicates_skipped"] == 1
    assert res2["train_rows"] + res2["eval_rows"] == 1
    # records_saved = "present in corpus": A + C -> 2
    status, saved = db.conn.execute(
        "SELECT status, records_saved FROM harvested_datasets"
    ).fetchone()
    assert (status, saved) == ("HARVESTED", 2)
    # the surviving A record is re-stamped with the new version
    a_record = next(r for r in _records(out) if r["full_code"] == CODE_A)
    assert a_record["sha"] == "sha2"
    db.close()


def test_foreign_owned_content_survives_owner_version_bump(tmp_path, monkeypatch):
    """Content written into python by org/py (owned globally by physics):
    org/py's re-harvest at a new sha must keep the python copy in the corpus
    (self-presence rewrite) — exactly once."""
    _patch_qa(monkeypatch)
    db = _db(tmp_path, "foreignsurv")
    cfg = _cfg(tmp_path, "foreignsurv")
    out = tmp_path / "out-foreignsurv" / "python"

    _run(cfg, db, "physics", {"org/phys": _rows(CODE_A)})  # global owner
    _run(cfg, db, "python", {"org/py": _rows(CODE_A)})  # python copy, writer org/py
    _run(cfg, db, "python", {"org/py": _rows(CODE_A)}, items=[_DS("org/py", "sha-v2", "2026-02-01")])

    records = _records(out)
    assert _codes(records) == [CODE_A]  # exactly one python copy survives
    assert records[0]["sha"] == "sha-v2"
    # and physics' copy is untouched
    assert _codes(_records(tmp_path / "out-foreignsurv" / "physics")) == [CODE_A]
    db.close()


# ------------------------- (c) dropped content is gone; split ownership persists


def test_dropped_content_gone_but_split_ownership_persists(tmp_path, monkeypatch):
    """v1-only content leaves the corpus on re-harvest (revise-to-latest) —
    yet its content_index split ownership persists, so returning content
    lands back on the SAME split."""
    _patch_qa(monkeypatch)
    db = _db(tmp_path, "dropped")
    cfg = _cfg(tmp_path, "dropped")
    out = tmp_path / "out-dropped" / "python"
    streams_a = {"org/ds": _rows(CODE_A)}
    streams_b = {"org/ds": _rows(CODE_B)}

    _run(cfg, db, "python", streams_a, items=[_DS("org/ds", "sha1", "2026-01-01")])
    side_v1 = _code_side(out, CODE_A)
    assert side_v1 is not None

    _run(cfg, db, "python", streams_b, items=[_DS("org/ds", "sha2", "2026-02-01")])
    assert _code_side(out, CODE_A) is None  # dropped upstream -> gone
    assert _codes(_records(out)) == [CODE_B]
    # split ownership outlives the content (never rebuilt/purged)
    claim = db.lookup_content(_sha(CODE_A))
    assert claim is not None
    assert claim["split"] == side_v1

    # v3 restores A upstream: it returns on its ORIGINAL split side
    _run(cfg, db, "python", {"org/ds": _rows(CODE_A, CODE_B)}, items=[_DS("org/ds", "sha3", "2026-03-01")])
    assert sorted(_codes(_records(out))) == sorted([CODE_A, CODE_B])
    assert _code_side(out, CODE_A) == side_v1
    status, saved = db.conn.execute(
        "SELECT status, records_saved FROM harvested_datasets"
    ).fetchone()
    assert (status, saved) == ("HARVESTED", 2)
    db.close()


# --------------------------------- (d) superseded staging physically purged


def test_superseded_staging_files_physically_purged(tmp_path, monkeypatch):
    _patch_qa(monkeypatch)
    db = _db(tmp_path, "purge")
    out = tmp_path / "out-purge" / "python"

    # v1 yields one fresh record + one quarantined record
    v1 = {"org/ds": [{"prompt": "fresh", "solution": CODE_A},
                     {"prompt": "stale", "solution": STALE_CODE}]}
    _run(_cfg(tmp_path, "purge"), db, "python", v1, items=[_DS("org/ds", "sha1", "2026-01-01")])
    assert _staging_names(out) == [f"{_stem('org/ds')}@sha1.jsonl"]
    assert _staging_names(out, quarantine=True) == [f"{_stem('org/ds')}@sha1.jsonl"]

    # v2 yields different fresh content, no stale rows
    v2 = {"org/ds": _rows(CODE_C)}
    _run(_cfg(tmp_path, "purge"), db, "python", v2, items=[_DS("org/ds", "sha2", "2026-02-01")])

    # both superseded staging classes are physically gone
    assert _staging_names(out) == [f"{_stem('org/ds')}@sha2.jsonl"]
    assert _staging_names(out, quarantine=True) == []
    assert _codes(_records(out)) == [CODE_C]
    quar = out / "quarantine.jsonl"
    assert not quar.read_text(encoding="utf-8").strip()
    db.close()


def test_version_bump_to_zero_rows_purges_staging(tmp_path, monkeypatch):
    """A v2 whose rows all vanish (e.g. zero normalized records) still purges
    the superseded staging — revise-to-latest, not content-hoarding."""
    _patch_qa(monkeypatch)
    db = _db(tmp_path, "purge0")
    out = tmp_path / "out-purge0" / "python"
    _run(_cfg(tmp_path, "purge0"), db, "python", {"org/ds": _rows(CODE_A)},
         items=[_DS("org/ds", "sha1", "2026-01-01")])
    assert _staging_names(out) == [f"{_stem('org/ds')}@sha1.jsonl"]

    _run(_cfg(tmp_path, "purge0"), db, "python", {"org/ds": _rows(CODE_B)},
         items=[_DS("org/ds", "sha2", "2026-02-01")])
    # only org_ds is the candidate; its re-harvest purges sha1
    assert _staging_names(out) == [f"{_stem('org/ds')}@sha2.jsonl"]
    assert _codes(_records(out)) == [CODE_B]

    # v3 with no harvestable content (oversize rows): nothing staged for
    # sha3, but the sha2 staging is still purged
    oversize = [{"prompt": "big", "solution": "x" * 2000}]
    _run(_cfg(tmp_path, "purge0"), db, "python", {"org/ds": oversize},
         items=[_DS("org/ds", "sha3", "2026-03-01")])
    assert _staging_names(out) == []
    assert _records(out) == []
    db.close()


# -------------------------------------------------- (e) legacy-tree migration


_LEGACY_TRAIN = (
    json.dumps({"domain": "python", "header": "h", "full_code": CODE_A,
                "unit_tests": [], "source_dataset": "org/old-a"}) + "\n"
    # append-era duplicate line (iter-1/backfill duplication)
    + json.dumps({"domain": "python", "header": "h", "full_code": CODE_A,
                  "unit_tests": [], "source_dataset": "org/old-a"}) + "\n"
    + json.dumps({"domain": "python", "header": "h", "full_code": CODE_B,
                  "unit_tests": [], "source_dataset": "org/old-a"}) + "\n"
)
_LEGACY_EVAL = (
    json.dumps({"domain": "python", "header": "h", "full_code": CODE_C,
                "unit_tests": [], "source_dataset": "org/old-b"}) + "\n"
)
_LEGACY_QUAR = (
    json.dumps({"domain": "python", "header": "h", "full_code": STALE_CODE,
                "unit_tests": [], "source_dataset": "org/old-a",
                "audit_failures": ["Deprecated API pattern: .iteritems("]}) + "\n"
    + json.dumps({"domain": "python", "header": "h", "full_code": STALE_CODE,
                  "unit_tests": [], "source_dataset": "org/old-a",
                  "audit_failures": ["Deprecated API pattern: .iteritems("]}) + "\n"
)


def _build_legacy_tree(out_dir: Path) -> None:
    out_dir.mkdir(parents=True, exist_ok=True)
    (out_dir / "train.jsonl").write_text(_LEGACY_TRAIN, encoding="utf-8")
    (out_dir / "eval.jsonl").write_text(_LEGACY_EVAL, encoding="utf-8")
    (out_dir / "quarantine.jsonl").write_text(_LEGACY_QUAR, encoding="utf-8")


def test_legacy_tree_ingested_deduped_and_phantom_presence_repaired(tmp_path, monkeypatch):
    _patch_qa(monkeypatch)  # no candidates will reach the LLM, but keep it hermetic
    db = _db(tmp_path, "legacy")
    # DB rows the migration stamps from: org/old-a recorded at sha1
    db.record_result("org/old-a", "python", "downloads", "sha-old-a", "2026-01-01",
                     "HARVESTED", records_saved=3)
    # org/old-b has no DB row -> sentinel staging key
    # phantom presence row: claimed content with NO physical backing anywhere
    db.claim_category_occurrence(_sha(CODE_F), "python", "org/ghost")

    out_dir = tmp_path / "out-legacy" / "python"
    _build_legacy_tree(out_dir)

    # empty candidate list: pure migration + compaction, no harvesting
    res = _run(_cfg(tmp_path, "legacy"), db, "python", {}, items=[])
    assert res["datasets_checked"] == 0

    # staging: per-(dataset, sha) files keyed on the DB-recorded revision
    assert _staging_names(out_dir) == [
        f"{_stem('org/old-a')}@sha-old-a.jsonl",
        f"{_stem('org/old-b')}@unknown.jsonl",
    ]
    assert _staging_names(out_dir, quarantine=True) == [f"{_stem('org/old-a')}@sha-old-a.jsonl"]

    # materialized output: content-deduped (the duplicate lines collapse)
    records = _records(out_dir)
    assert sorted(_codes(records)) == sorted([CODE_A, CODE_B, CODE_C])
    assert _codes(records).count(CODE_A) == 1
    quar_lines = (out_dir / "quarantine.jsonl").read_text(encoding="utf-8").splitlines()
    assert len(quar_lines) == 1  # duplicate quarantine lines collapse
    for rec in _all_records(out_dir):
        assert rec["sha"]  # migrated records are versioned now
        assert rec["harvested_at"]
    a_record = next(r for r in records if r["full_code"] == CODE_A)
    assert a_record["sha"] == "sha-old-a"

    # phantom presence row repaired: ghost content has no physical record
    assert db.lookup_category_occurrence(_sha(CODE_F), "python") is None
    # real presence rows mirror the physical corpus
    assert db.lookup_category_occurrence(_sha(CODE_A), "python") is not None

    # migration is one-shot: flag set, second run is a pure no-op
    assert db.get_meta("legacy_tree_ingested:python") is not None
    (out_dir / "train.jsonl").write_text(_LEGACY_TRAIN, encoding="utf-8")  # stale-looking again
    _run(_cfg(tmp_path, "legacy"), db, "python", {}, items=[])
    assert sorted(_codes(_records(out_dir))) == sorted([CODE_A, CODE_B, CODE_C])
    db.close()


def test_legacy_migration_is_idempotent_under_crash_resume(tmp_path, monkeypatch):
    """Simulate a crash after partial migration: re-detection re-ingests and
    converges without duplicating staged content."""
    _patch_qa(monkeypatch)
    db = _db(tmp_path, "legres")
    db.record_result("org/old-a", "python", "downloads", "sha-old-a", "2026-01-01",
                     "HARVESTED", records_saved=3)
    out_dir = tmp_path / "out-legres" / "python"
    _build_legacy_tree(out_dir)

    # partial migration: one dataset's staging already written, flag NOT set
    staging = out_dir / "staging"
    staging.mkdir(parents=True, exist_ok=True)
    rec_a = json.loads(_LEGACY_TRAIN.splitlines()[0])
    (staging / f"{_stem('org/old-a')}@sha-old-a.jsonl").write_text(
        json.dumps(rec_a) + "\n", encoding="utf-8")

    _run(_cfg(tmp_path, "legres"), db, "python", {}, items=[])

    records = _records(out_dir)
    assert sorted(_codes(records)) == sorted([CODE_A, CODE_B, CODE_C])
    assert _codes(records).count(CODE_A) == 1  # merged, not duplicated
    db.close()


def test_legacy_tree_reharvest_purges_migrated_staging(tmp_path, monkeypatch):
    """After migration, a normal re-harvest at a new sha purges the migrated
    staging — the append-era corpus starts participating in versioning."""
    _patch_qa(monkeypatch)
    db = _db(tmp_path, "legreh")
    db.record_result("org/old-a", "python", "downloads", "sha-old-a", "2026-01-01",
                     "HARVESTED", records_saved=3)
    out_dir = tmp_path / "out-legreh" / "python"
    _build_legacy_tree(out_dir)

    _run(_cfg(tmp_path, "legreh"), db, "python", {}, items=[])  # migrate
    assert _staging_names(out_dir) == [
        f"{_stem('org/old-a')}@sha-old-a.jsonl",
        f"{_stem('org/old-b')}@unknown.jsonl",
    ]

    _run(_cfg(tmp_path, "legreh"), db, "python", {"org/old-a": _rows(CODE_D)},
         items=[_DS("org/old-a", "sha-new", "2026-06-01")])
    # only org/old-a was re-harvested; org/old-b's migrated staging is
    # untouched (its dataset was not a candidate)
    assert _staging_names(out_dir) == [
        f"{_stem('org/old-a')}@sha-new.jsonl",
        f"{_stem('org/old-b')}@unknown.jsonl",
    ]
    assert sorted(_codes(_records(out_dir))) == sorted([CODE_C, CODE_D])
    db.close()


# ------------------------------------------- (f) quarantine idempotency


def test_quarantine_never_duplicates_across_sha_changes(tmp_path, monkeypatch):
    _patch_qa(monkeypatch)
    db = _db(tmp_path, "quaridem")
    cfg = _cfg(tmp_path, "quaridem")
    out = tmp_path / "out-quaridem" / "python"
    streams = {"org/stale": [{"prompt": "legacy helper", "solution": STALE_CODE}]}

    res1 = _run(cfg, db, "python", streams, items=[_DS("org/stale", "sha1", "2026-01-01")])
    assert res1["quarantined"] == 1
    quar_lines = (out / "quarantine.jsonl").read_text(encoding="utf-8").splitlines()
    assert len(quar_lines) == 1

    # re-harvest at a NEW sha with the same stale row: rewrite, not append
    res2 = _run(cfg, db, "python", streams, items=[_DS("org/stale", "sha2", "2026-02-01")])
    assert res2["quarantined"] == 1
    quar_lines = (out / "quarantine.jsonl").read_text(encoding="utf-8").splitlines()
    assert len(quar_lines) == 1
    rec = json.loads(quar_lines[0])
    assert rec["sha"] == "sha2"  # re-stamped with the new version
    assert _staging_names(out, quarantine=True) == [f"{_stem('org/stale')}@sha2.jsonl"]

    # same-sha re-run (HARVESTED_EMPTY is re-eligible, R-3): still one line
    res3 = _run(cfg, db, "python", streams, items=[_DS("org/stale", "sha2", "2026-02-01")])
    assert res3["quarantined"] == 1
    assert len((out / "quarantine.jsonl").read_text(encoding="utf-8").splitlines()) == 1
    db.close()


# ------------------------------------------------------ (g) crash safety


def test_torn_materialized_file_self_heals_from_staging(tmp_path, monkeypatch):
    _patch_qa(monkeypatch)
    db = _db(tmp_path, "heal")
    cfg = _cfg(tmp_path, "heal")
    out = tmp_path / "out-heal" / "python"
    items = [_DS("org/ds", "sha1", "2026-01-01")]
    streams = {"org/ds": _rows(CODE_A, CODE_B)}
    _run(cfg, db, "python", streams, items=items)
    expected = sorted(_codes(_records(out)))
    assert expected == sorted([CODE_A, CODE_B])

    # simulate a torn/interrupted compaction: truncated + garbage lines
    train = out / "train.jsonl"
    original = train.read_text(encoding="utf-8")
    train.write_text(original[: len(original) // 2] + '{"partial": ', encoding="utf-8")

    # next run (upstream unchanged -> datasets skipped): category-start
    # compaction rewrites the torn file from staging
    res = _run(cfg, db, "python", streams, items=items)
    assert res["datasets_skipped"] == 1
    assert sorted(_codes(_records(out))) == expected
    for name in ("train.jsonl", "eval.jsonl", "quarantine.jsonl"):
        for line in (out / name).read_text(encoding="utf-8").splitlines():
            if line:
                json.loads(line)  # every materialized line is valid JSON
    db.close()


def test_crashed_write_purge_window_reconciles(tmp_path, monkeypatch):
    """A run that crashed between its staging write and the superseded purge
    leaves two staging versions; the next run's reconciliation drops the
    uncommitted one (the DB-authorized version's file exists)."""
    _patch_qa(monkeypatch)
    db = _db(tmp_path, "window")
    cfg = _cfg(tmp_path, "window")
    out = tmp_path / "out-window" / "python"
    streams = {"org/ds": _rows(CODE_A)}
    _run(cfg, db, "python", streams, items=[_DS("org/ds", "sha1", "2026-01-01")])
    assert _staging_names(out) == [f"{_stem('org/ds')}@sha1.jsonl"]

    # simulate the crash state: an uncommitted sha2 staging copy exists AND
    # the DB committed sha2 as the harvested version
    staging = out / "staging"
    (staging / f"{_stem('org/ds')}@sha2.jsonl").write_text(
        (staging / f"{_stem('org/ds')}@sha1.jsonl").read_text(encoding="utf-8"), encoding="utf-8")
    db.record_result("org/ds", "python", "downloads", "sha2", "2026-02-01",
                     "HARVESTED", records_saved=1)

    # next run: org/ds is no longer a candidate — reconciliation alone must
    # drop the superseded sha1 staging (authorized sha2 file exists)
    _run(cfg, db, "python", {"org/other": _rows(CODE_E)},
         items=[_DS("org/other", "shaX", "2026-03-01")])
    assert _staging_names(out) == [
        f"{_stem('org/ds')}@sha2.jsonl",
        f"{_stem('org/other')}@shaX.jsonl",
    ]
    assert sorted(_codes(_records(out))) == sorted([CODE_A, CODE_E])
    db.close()


# ------------------- QAQC iteration-2 F-1: orphan policy for pre-injective stems


def test_pre_injective_stem_orphan_is_rehomed(tmp_path, monkeypatch):
    """ORPHAN POLICY (F-1 follow-up): staging files written by iteration-1-era
    code under the old non-injective names are re-homed onto their dataset's
    injective stem at reconciliation — content preserved (no loss vector),
    purge/versioning control restored."""
    _patch_qa(monkeypatch)
    db = _db(tmp_path, "orphan")
    cfg = _cfg(tmp_path, "orphan")
    out = tmp_path / "out-orphan" / "python"

    _run(cfg, db, "python", {"org/ds": _rows(CODE_A)}, items=[_DS("org/ds", "sha1", "2026-01-01")])

    # simulate an iteration-1-era staging file: old (non-injective) name,
    # records belonging to a dataset that is NOT a candidate this run
    old_name = f"{gh._sanitize_dataset_id('org/other')}@shaX.jsonl"
    staging = out / "staging"
    old_record = {
        "domain": "python", "header": "h", "full_code": CODE_E,
        "unit_tests": [], "source_dataset": "org/other",
        "sha": "shaX", "harvested_at": "2026-01-01T00:00:00+00:00",
    }
    (staging / old_name).write_text(json.dumps(old_record) + "\n", encoding="utf-8")

    # re-harvest org/ds at a new sha (org/other not a candidate): the
    # category-start reconciliation re-homes the orphan instead of losing it
    _run(cfg, db, "python", {"org/ds": _rows(CODE_B)}, items=[_DS("org/ds", "sha2", "2026-02-01")])

    assert _staging_names(out) == [
        f"{_stem('org/ds')}@sha2.jsonl",
        f"{_stem('org/other')}@shaX.jsonl",
    ]
    assert sorted(_codes(_records(out))) == sorted([CODE_B, CODE_E])  # content preserved
    db.close()


def test_pre_injective_stem_orphan_merges_when_target_exists(tmp_path, monkeypatch):
    """Orphan whose injective target already exists (same dataset+sha):
    merged content-deduped with the target authoritative; the orphan file
    disappears and its unique content survives exactly once."""
    _patch_qa(monkeypatch)
    db = _db(tmp_path, "orphan2")
    cfg = _cfg(tmp_path, "orphan2")
    out = tmp_path / "out-orphan2" / "python"

    _run(cfg, db, "python", {"org/ds": _rows(CODE_A)}, items=[_DS("org/ds", "sha1", "2026-01-01")])

    # old-stem orphan for the SAME (dataset, sha): one duplicate of the
    # new-era record plus one record the new-era file does not carry
    staging = out / "staging"
    new_file = staging / f"{_stem('org/ds')}@sha1.jsonl"
    duplicate = json.loads(new_file.read_text(encoding="utf-8").splitlines()[0])
    extra = {
        "domain": "python", "header": "h", "full_code": CODE_F,
        "unit_tests": [], "source_dataset": "org/ds",
        "sha": "sha1", "harvested_at": "2026-01-01T00:00:00+00:00",
    }
    old_name = f"{gh._sanitize_dataset_id('org/ds')}@sha1.jsonl"
    (staging / old_name).write_text(
        json.dumps(duplicate) + "\n" + json.dumps(extra) + "\n", encoding="utf-8")

    # same-sha re-run: org/ds is HARVESTED@sha1 -> skipped, but the
    # category-start reconciliation still processes the orphan
    _run(cfg, db, "python", {"org/ds": _rows(CODE_A)}, items=[_DS("org/ds", "sha1", "2026-01-01")])

    assert _staging_names(out) == [f"{_stem('org/ds')}@sha1.jsonl"]  # orphan merged away
    assert sorted(_codes(_records(out))) == sorted([CODE_A, CODE_F])  # deduped, extra kept
    db.close()


def test_atomic_materialization_never_leaves_torn_file(tmp_path, monkeypatch):
    """os.replace atomicity: a simulated crash mid-compaction leaves the
    split file fully-old or fully-new (never torn); the next run heals."""
    _patch_qa(monkeypatch)
    db = _db(tmp_path, "atomic")
    cfg = _cfg(tmp_path, "atomic")
    out = tmp_path / "out-atomic" / "python"
    items = [_DS("org/ds", "sha1", "2026-01-01")]
    streams = {"org/ds": _rows(CODE_A, CODE_B)}
    _run(cfg, db, "python", streams, items=items)
    train = out / "train.jsonl"
    original = train.read_text(encoding="utf-8")  # fully-old snapshot

    real_replace = os.replace
    with pytest.MonkeyPatch.context() as mp:

        def crashing_replace(src, dst):
            if Path(dst).name == "train.jsonl":
                raise OSError("simulated crash mid-compaction")
            return real_replace(src, dst)

        mp.setattr(gh.os, "replace", crashing_replace)
        with pytest.raises(OSError):
            _run(cfg, db, "python", streams, items=items)  # datasets skipped, compaction runs

    # the file is byte-identical to the pre-crash snapshot: never torn
    assert train.read_text(encoding="utf-8") == original
    # the leftover temp file from the crashed write exists...
    assert (out / "train.jsonl.tmp").exists()

    # ...and the next healthy run heals it, leaving no temp files anywhere
    _run(cfg, db, "python", streams, items=items)
    assert train.read_text(encoding="utf-8") == original  # same content, compacted
    assert sorted(_codes(_records(out))) == sorted([CODE_A, CODE_B])
    assert list((tmp_path / "out-atomic").glob("**/*.tmp")) == []
    db.close()


# ------------------ (h) materialized split sides match content_index claims


def test_materialized_split_sides_match_content_index_claims(tmp_path, monkeypatch):
    _patch_qa(monkeypatch)
    db = _db(tmp_path, "sides")
    cfg = _cfg(tmp_path, "sides", ratio=0.5)
    streams = {
        "org/one": _rows(CODE_A, CODE_B),
        "org/two": _rows(CODE_B, CODE_C),
        "org/three": _rows(CODE_A, CODE_C, CODE_D),
    }
    _run(cfg, db, "python", streams)
    out = tmp_path / "out-sides" / "python"

    train_shas = set()
    eval_shas = set()
    for side in ("train", "eval"):
        path = out / f"{side}.jsonl"
        for line in path.read_text(encoding="utf-8").splitlines():
            if line:
                (train_shas if side == "train" else eval_shas).add(_sha(json.loads(line)["full_code"]))
    assert train_shas.isdisjoint(eval_shas)
    assert len(train_shas) + len(eval_shas) == 4

    for content_sha, expected_side in [(s, "train") for s in train_shas] + [
        (s, "eval") for s in eval_shas
    ]:
        claim = db.lookup_content(content_sha)
        assert claim is not None
        assert claim["split"] == expected_side  # every record sits on its owned split
    # and the presence ledger mirrors exactly the materialized corpus
    presence_rows = db.conn.execute(
        "SELECT COUNT(*) FROM content_category WHERE category='python'"
    ).fetchone()[0]
    assert presence_rows == 4
    db.close()


# ---------------------------------------------- (i) user_version gating


def test_fresh_dbs_are_versioned_and_backfill_does_not_rerun(tmp_path):
    db = _db(tmp_path, "gate")
    version = db.conn.execute("PRAGMA user_version").fetchone()[0]
    assert version == SCHEMA_VERSION

    # simulate a mid-flight state on a VERSIONED db: index claim, no presence
    db.claim_content(_sha(CODE_A), "train", "org/x", "python")
    db.conn.execute("DELETE FROM content_category WHERE category='python'")
    db.conn.commit()
    db.close()

    db2 = HarvesterStateDB(str(tmp_path / "state-gate.db"))  # reopen
    # gated: the every-open backfill does NOT re-create the presence row
    assert db2.lookup_category_occurrence(_sha(CODE_A), "python") is None
    assert db2.conn.execute("PRAGMA user_version").fetchone()[0] == SCHEMA_VERSION
    db2.close()


def test_pre_r2_db_backfills_exactly_once_and_bumps_version(tmp_path):
    # genuine pre-R-2 (iteration-1) state: content_index rows, no
    # content_category table, user_version 0
    db_path = str(tmp_path / "state-prer2.db")
    conn = sqlite3.connect(db_path)
    conn.execute(
        """
        CREATE TABLE content_index (
            content_sha256 TEXT PRIMARY KEY,
            split TEXT NOT NULL,
            first_source_dataset TEXT NOT NULL,
            first_category TEXT NOT NULL,
            first_seen_at TEXT NOT NULL
        )
        """
    )
    conn.execute(
        "INSERT INTO content_index VALUES (?, 'train', 'org/first', 'python', '2026-01-01T00:00:00+00:00')",
        (_sha(CODE_A),),
    )
    conn.commit()
    conn.close()

    db = HarvesterStateDB(db_path)  # open -> one-shot backfill + version bump
    assert db.conn.execute("PRAGMA user_version").fetchone()[0] == SCHEMA_VERSION
    presence = db.lookup_category_occurrence(_sha(CODE_A), "python")
    assert presence is not None
    assert presence["first_source_dataset"] == "org/first"
    # split ownership untouched by the backfill
    assert db.lookup_content(_sha(CODE_A))["split"] == "train"

    # wipe the presence ledger and reopen: gated, never re-backfilled
    db.conn.execute("DELETE FROM content_category WHERE category='python'")
    db.conn.commit()
    db.close()
    db2 = HarvesterStateDB(db_path)
    assert db2.lookup_category_occurrence(_sha(CODE_A), "python") is None
    db2.close()


if __name__ == "__main__":
    raise SystemExit("Run via pytest")
