"""Regression tests for remediation R-4 (content-ownership split + exact dedup).

Covers AUDIT_REPORT finding C-4 (probe P8): the train/eval split hash must key
on sha256(full_code) ONLY — never the header — and a SQLite content index
(HarvesterStateDB.content_index) must give every content hash a single,
permanently-owned split across datasets, categories, and re-runs (the stored
split beats any later eval_holdout_ratio change). Exact duplicate content
within a category is skipped and counted in `duplicates_skipped`; the same
content under a different category is written (per-category NCM specialists)
but forced to the owner's split and counted in `cross_category_duplicates`.

No network access: ask_gemma_schema_map is monkeypatched; the `datasets`
package is never imported.
"""

import hashlib
import json
import sqlite3
import sys
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Dict, List, Optional

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import gemma_dataset_harvester as gh
from gemma_dataset_harvester import HarvesterStateDB, harvest_category, is_eval_holdout


QA_MAP = {  # non-raw paired Q&A schema: header/target columns, no AST slicing
    "accept": True,
    "reason": "instruction/code pairs",
    "header_col": "prompt",
    "target_col": "solution",
    "test_col": None,
    "is_raw_code_file": False,
}

# NOTE: no trailing newline — normalize_row strips row targets, so these
# constants must equal the exact `full_code` that reaches the content index.
CODE_A = 'def add(a: int, b: int) -> int:\n    """Add."""\n    return a + b'
CODE_B = 'def sub(a: int, b: int) -> int:\n    """Sub."""\n    return a - b'
CODE_C = 'def mul(a: int, b: int) -> int:\n    """Mul."""\n    return a * b'
CODE_D = 'def div(a: int, b: int) -> int:\n    """Div."""\n    return a // b'


def _sha(code: str) -> str:
    return hashlib.sha256(code.encode("utf-8")).hexdigest()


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


def _split_side(out_dir: Path) -> str:
    """The (single) split file that holds records under a category dir."""
    sides = [
        side
        for side in ("train", "eval")
        if (out_dir / f"{side}.jsonl").exists() and (out_dir / f"{side}.jsonl").read_text(encoding="utf-8").strip()
    ]
    assert len(sides) == 1, f"expected records in exactly one split, got {sides}"
    return sides[0]


# ------------------------------------------------ (a) probe P8 property: split key


@pytest.mark.parametrize("ratio", [0.05, 0.10, 0.5, 0.95])
def test_same_code_across_header_variants_lands_in_exactly_one_split(ratio: float):
    # 250+ header variants over identical full_code -> a single split side
    sides = {is_eval_holdout({"header": f"variant {i}", "full_code": CODE_A}, ratio) for i in range(250)}
    assert len(sides) == 1  # probe P8's defect: header variation must not straddle splits

    # the header is not part of the split key at all
    assert is_eval_holdout({"full_code": CODE_A}, ratio) == is_eval_holdout({"header": "anything", "full_code": CODE_A}, ratio)


def test_split_key_depends_on_content_only():
    for other_code in (CODE_B, CODE_C, CODE_D):
        # different content may split differently, but the header never matters
        for header in ("", "variant 0", "variant 14", "completely different prompt"):
            assert is_eval_holdout({"header": header, "full_code": other_code}, 0.10) == is_eval_holdout(
                {"full_code": other_code}, 0.10
            )


# --------------------------------- (b) cross-dataset exact duplicate: skip + count


def test_cross_dataset_exact_duplicate_skipped_and_counted(tmp_path, monkeypatch):
    monkeypatch.setattr(gh, "ask_gemma_schema_map", lambda **kwargs: dict(QA_MAP))
    db = _db(tmp_path, "xdup")
    res = _run(_cfg(tmp_path, "xdup"), db, "python", {"org/first": _rows(CODE_A), "org/second": _rows(CODE_A)})

    assert res["duplicates_skipped"] == 1
    records = _records(tmp_path / "out-xdup" / "python")
    assert len(records) == 1  # exactly one copy in the output files
    assert records[0]["source_dataset"] == "org/first"

    # the first dataset owns the content; the all-duplicate dataset yields zero
    # new records. R-5 (carried R-4, flagged adaptation): healthy all-duplicate
    # datasets now record the terminal HARVESTED_DUP_ONLY status instead of
    # wearing HARVESTED_EMPTY -> YIELD_EXHAUSTED.
    rows = db.conn.execute(
        "SELECT dataset_id, status, records_saved FROM harvested_datasets ORDER BY dataset_id"
    ).fetchall()
    assert rows == [("org/first", "HARVESTED", 1), ("org/second", "HARVESTED_DUP_ONLY", 0)]
    claim = db.lookup_content(_sha(CODE_A))
    assert claim is not None
    assert claim["first_source_dataset"] == "org/first"
    assert claim["first_category"] == "python"
    db.close()


def test_within_dataset_duplicate_rows_skipped(tmp_path, monkeypatch):
    monkeypatch.setattr(gh, "ask_gemma_schema_map", lambda **kwargs: dict(QA_MAP))
    db = _db(tmp_path, "wdup")
    res = _run(_cfg(tmp_path, "wdup"), db, "python", {"org/dup": _rows(CODE_A, CODE_A)})

    assert res["duplicates_skipped"] == 1
    assert len(_records(tmp_path / "out-wdup" / "python")) == 1
    # no double counting: one on-disk record -> records_saved == 1
    status, saved = db.conn.execute("SELECT status, records_saved FROM harvested_datasets").fetchone()
    assert (status, saved) == ("HARVESTED", 1)
    db.close()


# ------------------------- (c) cross-category policy: written, owner's split


def test_cross_category_content_written_in_both_dirs_with_owner_split(tmp_path, monkeypatch):
    monkeypatch.setattr(gh, "ask_gemma_schema_map", lambda **kwargs: dict(QA_MAP))
    db = _db(tmp_path, "xcat")
    cfg = _cfg(tmp_path, "xcat", ratio=0.5)

    _run(cfg, db, "physics", {"org/phys": _rows(CODE_A)})  # claims ownership
    res = _run(cfg, db, "python", {"org/py": _rows(CODE_A)})  # same content, new category

    assert res["cross_category_duplicates"] == 1
    assert res["duplicates_skipped"] == 0
    phys_records = _records(tmp_path / "out-xcat" / "physics")
    py_records = _records(tmp_path / "out-xcat" / "python")
    assert len(phys_records) == 1 and len(py_records) == 1

    # both category copies live on the SAME (globally-owned) split side
    assert _split_side(tmp_path / "out-xcat" / "physics") == _split_side(tmp_path / "out-xcat" / "python")

    # ownership is never re-assigned by the cross-category write
    claim = db.lookup_content(_sha(CODE_A))
    assert claim["first_source_dataset"] == "org/phys"
    assert claim["first_category"] == "physics"
    db.close()


# ------------------------------------------- (d) content index persistence


def test_content_index_claims_survive_db_reopen(tmp_path):
    db = _db(tmp_path, "persist")
    db.claim_content(_sha(CODE_A), "train", "org/first", "python")
    db.close()

    db2 = HarvesterStateDB(str(tmp_path / "state-persist.db"))
    claim = db2.lookup_content(_sha(CODE_A))
    assert claim is not None
    assert claim["split"] == "train"
    assert claim["first_source_dataset"] == "org/first"
    assert claim["first_category"] == "python"
    assert claim["first_seen_at"]

    # a later claim (different split/dataset/category) never overwrites the owner
    db2.claim_content(_sha(CODE_A), "eval", "org/other", "physics")
    claim2 = db2.lookup_content(_sha(CODE_A))
    assert claim2["split"] == "train"
    assert claim2["first_source_dataset"] == "org/first"
    assert claim2["first_category"] == "python"
    db2.close()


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


def test_content_index_table_added_to_preexisting_db(tmp_path):
    db_path = str(tmp_path / "legacy.db")
    conn = sqlite3.connect(db_path)
    conn.execute(_OLD_SCHEMA)  # pre-R-3/R-4 schema: no attempts, no content_index
    conn.commit()
    conn.close()

    db = HarvesterStateDB(db_path)  # opens cleanly and migrates
    assert db.lookup_content("deadbeef") is None
    db.claim_content("deadbeef", "eval", "org/old", "python")
    assert db.lookup_content("deadbeef")["split"] == "eval"
    db.close()


# -------------------------------- (e) ratio-change stability of claimed splits


def test_ratio_change_never_reshuffles_claimed_cross_category_content(tmp_path, monkeypatch):
    monkeypatch.setattr(gh, "ask_gemma_schema_map", lambda **kwargs: dict(QA_MAP))
    db = _db(tmp_path, "ratio")
    # run 1: ratio 1.0 -> every record lands in eval; ownership recorded
    _run(_cfg(tmp_path, "ratio", ratio=1.0), db, "physics", {"org/phys": _rows(CODE_A)})
    assert _split_side(tmp_path / "out-ratio" / "physics") == "eval"

    # run 2: ratio 0.0 would send everything to train — the stored split wins
    res = _run(_cfg(tmp_path, "ratio", ratio=0.0), db, "python", {"org/py": _rows(CODE_A)})
    assert res["cross_category_duplicates"] == 1
    assert _split_side(tmp_path / "out-ratio" / "python") == "eval"
    assert not (tmp_path / "out-ratio" / "python" / "train.jsonl").read_text(encoding="utf-8").strip()
    assert db.lookup_content(_sha(CODE_A))["split"] == "eval"
    db.close()


def test_ratio_change_never_reshuffles_same_category_reharvest(tmp_path, monkeypatch):
    monkeypatch.setattr(gh, "ask_gemma_schema_map", lambda **kwargs: dict(QA_MAP))
    db = _db(tmp_path, "ratio2")
    streams = {"org/py": _rows(CODE_A)}
    _run(_cfg(tmp_path, "ratio2", ratio=1.0), db, "python", streams)
    assert _split_side(tmp_path / "out-ratio2" / "python") == "eval"

    # upstream sha changes but row content is unchanged; ratio is now 0.0
    res = _run(
        _cfg(tmp_path, "ratio2", ratio=0.0),
        db,
        "python",
        streams,
        items=[_DS("org/py", "sha-v2", "2026-02-01")],
    )
    assert res["duplicates_skipped"] == 1
    out = tmp_path / "out-ratio2" / "python"
    # no reshuffle and no duplicate append: still exactly one record, in eval
    assert _split_side(out) == "eval"
    assert len(_records(out)) == 1
    # the idempotent re-harvest still counts as this dataset's record in the corpus
    status, saved = db.conn.execute("SELECT status, records_saved FROM harvested_datasets").fetchone()
    assert (status, saved) == ("HARVESTED", 1)
    db.close()


# ------------------------------- (f) quarantine path never claims the index


def test_quarantined_stale_records_never_claim_the_content_index(tmp_path, monkeypatch):
    monkeypatch.setattr(gh, "ask_gemma_schema_map", lambda **kwargs: dict(QA_MAP))
    db = _db(tmp_path, "quar")
    cfg = _cfg(tmp_path, "quar")
    stale = "def legacy(df):\n    return list(df.iteritems())\n"
    streams = {"org/stale": [{"prompt": "legacy helper", "solution": stale}]}

    res1 = _run(cfg, db, "python", streams)
    assert res1["quarantined"] == 1
    assert res1["duplicates_skipped"] == 0
    assert db.lookup_content(_sha(stale)) is None  # quarantine path never claims

    # HARVESTED_EMPTY is re-eligible (R-3): the re-harvest quarantines AGAIN —
    # proof that the stale content was never claimed (a claim would have made
    # the second pass a same-category duplicate skip instead)
    res2 = _run(cfg, db, "python", streams)
    assert res2["quarantined"] == 1
    assert res2["duplicates_skipped"] == 0
    quar_path = tmp_path / "out-quar" / "python" / "quarantine.jsonl"
    # R-2 deviation (flagged, binding handoff (d)): versioned quarantine
    # staging + content-deduping compaction means re-quarantines never
    # duplicate quarantine lines, so the file holds ONE line, not two. The
    # re-quarantine itself (res2["quarantined"] == 1, the counters above and
    # the absence of a content_index claim below) still proves the content
    # was never claimed — the original intent of this test.
    assert len(quar_path.read_text(encoding="utf-8").splitlines()) == 1
    assert db.lookup_content(_sha(stale)) is None
    db.close()


# ------------- (g) content-level train/eval disjointness across datasets


def test_train_eval_disjoint_on_content_after_multi_dataset_harvest(tmp_path, monkeypatch):
    monkeypatch.setattr(gh, "ask_gemma_schema_map", lambda **kwargs: dict(QA_MAP))
    db = _db(tmp_path, "disjoint")
    streams = {
        "org/one": _rows(CODE_A, CODE_B),
        "org/two": _rows(CODE_B, CODE_C),
        "org/three": _rows(CODE_A, CODE_C, CODE_D),
    }
    res = _run(_cfg(tmp_path, "disjoint", ratio=0.4), db, "python", streams)

    train = [json.loads(line) for line in (tmp_path / "out-disjoint" / "python" / "train.jsonl").read_text(encoding="utf-8").splitlines() if line]
    eval_path = tmp_path / "out-disjoint" / "python" / "eval.jsonl"
    evalr = (
        [json.loads(line) for line in eval_path.read_text(encoding="utf-8").splitlines() if line]
        if eval_path.exists()
        else []
    )
    train_shas = {_sha(r["full_code"]) for r in train}
    eval_shas = {_sha(r["full_code"]) for r in evalr}
    assert train_shas.isdisjoint(eval_shas)  # C-4: no content straddles train/eval

    # every distinct content appears exactly once (exact dups skipped, not re-written)
    assert len(train) + len(evalr) == 4
    assert len(train_shas | eval_shas) == 4
    assert res["duplicates_skipped"] == 3

    # every written record sits in the split owned by its content index claim
    for rec, side in [(r, "train") for r in train] + [(r, "eval") for r in evalr]:
        claim = db.lookup_content(_sha(rec["full_code"]))
        assert claim is not None
        assert claim["split"] == side
    db.close()


# ------------- QAQC iteration-2, F-1: per-category dedup of foreign-owned content


def test_cross_category_content_deduped_across_datasets_in_destination_category(tmp_path, monkeypatch):
    """h2: physics owns CODE_A; TWO python datasets bring the same content ->
    exactly ONE physical python copy. The first occurrence is the
    cross-category duplicate (written, owner's split); the second is an
    exact-duplicate skip."""
    monkeypatch.setattr(gh, "ask_gemma_schema_map", lambda **kwargs: dict(QA_MAP))
    db = _db(tmp_path, "h2")
    cfg = _cfg(tmp_path, "h2")
    _run(cfg, db, "physics", {"org/phys": _rows(CODE_A)})  # global owner
    res = _run(cfg, db, "python", {"org/py1": _rows(CODE_A), "org/py2": _rows(CODE_A)})

    assert res["cross_category_duplicates"] == 1  # first occurrence only
    assert res["duplicates_skipped"] == 1
    py_records = _records(tmp_path / "out-h2" / "python")
    assert len(py_records) == 1
    assert py_records[0]["source_dataset"] == "org/py1"
    # both category dirs carry the record on the owner's split
    assert _split_side(tmp_path / "out-h2" / "physics") == _split_side(tmp_path / "out-h2" / "python")
    # global ownership and split untouched by either python write
    claim = db.lookup_content(_sha(CODE_A))
    assert claim["first_source_dataset"] == "org/phys"
    assert claim["first_category"] == "physics"
    db.close()


def test_cross_category_reharvest_after_sha_bump_appends_no_new_copy(tmp_path, monkeypatch):
    """h3: repeated cross-category re-harvest (upstream sha bump, unchanged
    content) must not append additional copies of foreign-owned content."""
    monkeypatch.setattr(gh, "ask_gemma_schema_map", lambda **kwargs: dict(QA_MAP))
    db = _db(tmp_path, "h3")
    cfg = _cfg(tmp_path, "h3")
    _run(cfg, db, "physics", {"org/phys": _rows(CODE_A)})
    res1 = _run(cfg, db, "python", {"org/py": _rows(CODE_A)})
    res2 = _run(cfg, db, "python", {"org/py": _rows(CODE_A)}, items=[_DS("org/py", "sha-v2", "2026-02-01")])

    assert res1["cross_category_duplicates"] == 1
    assert res1["train_rows"] + res1["eval_rows"] == 1
    # idempotent re-harvest: skipped, nothing written, no new cross-category count
    assert res2["duplicates_skipped"] == 1
    assert res2["cross_category_duplicates"] == 0
    assert res2["train_rows"] == 0 and res2["eval_rows"] == 0
    assert len(_records(tmp_path / "out-h3" / "python")) == 1
    db.close()


def test_within_dataset_duplicate_rows_in_foreign_category_written_once(tmp_path, monkeypatch):
    """h4: a SINGLE dataset with duplicate rows whose content is owned by a
    foreign category: one physical copy, one duplicate skip, one cross-category
    count — and no double counting of records_saved."""
    monkeypatch.setattr(gh, "ask_gemma_schema_map", lambda **kwargs: dict(QA_MAP))
    db = _db(tmp_path, "h4")
    cfg = _cfg(tmp_path, "h4")
    _run(cfg, db, "physics", {"org/phys": _rows(CODE_B)})  # global owner
    res = _run(cfg, db, "python", {"org/py1": _rows(CODE_B, CODE_B)})

    assert len(_records(tmp_path / "out-h4" / "python")) == 1
    assert res["duplicates_skipped"] == 1
    assert res["cross_category_duplicates"] == 1  # only the written occurrence
    status, saved = db.conn.execute("SELECT status, records_saved FROM harvested_datasets").fetchone()
    assert (status, saved) == ("HARVESTED", 1)
    db.close()


# ---------------------------------------- mid-flight DB backfill of the presence table


def test_content_category_backfill_for_midflight_dbs(tmp_path, monkeypatch):
    """DBs written by iteration 1 have content_index rows but no presence
    ledger; opening a pre-R-2 database (user_version < 2) must backfill so
    the owning category's content is deduped while split ownership is
    preserved.

    R-2 deviations (flagged): (1) the original construction simulated a
    mid-flight DB via manual claim_content on a FRESH database; fresh
    databases are user_version-gated at creation now, so the simulation
    must build a genuine pre-R-2 database instead. (2) R-2 treats
    content_category as a derived cache rebuilt from the materialized
    staging set during compaction, so the backfilled (phantom) presence row
    is REPAIRED — the content is physically written exactly once, on the
    preserved owner's split — instead of suppressing the write.
    records_saved keeps the ratified "present in corpus" semantics.
    """
    db_path = str(tmp_path / "state-backfill.db")
    conn = sqlite3.connect(db_path)
    # pre-R-2 mid-flight state: content_index recorded, content_category
    # table absent, user_version 0 (a fresh DB gets versioned at creation)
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

    db2 = HarvesterStateDB(db_path)  # reopen -> backfill runs (user_version < 2)
    presence = db2.lookup_category_occurrence(_sha(CODE_A), "python")
    assert presence is not None
    assert presence["first_source_dataset"] == "org/first"
    # backfilled occurrences behave like fresh ones: a second claim is a no-op
    assert db2.claim_category_occurrence(_sha(CODE_A), "python", "org/other") is False
    # split ownership survives the backfill untouched
    assert db2.lookup_content(_sha(CODE_A))["split"] == "train"

    # behavioral effect (R-2 semantics): the backfilled presence row is
    # phantom (no staging backs it), so compaction repairs it — the content
    # is physically written exactly once, on the split owned by the
    # preserved claim
    monkeypatch.setattr(gh, "ask_gemma_schema_map", lambda **kwargs: dict(QA_MAP))
    res = _run(_cfg(tmp_path, "backfill"), db2, "python", {"org/first": _rows(CODE_A)})
    assert res["datasets_harvested"] == 1
    records = _records(tmp_path / "out-backfill" / "python")
    assert len(records) == 1  # physically present exactly once
    assert records[0]["source_dataset"] == "org/first"
    assert records[0]["sha"]  # R-2: every record carries a non-empty sha
    assert _split_side(tmp_path / "out-backfill" / "python") == "train"  # owner split preserved
    status, saved = db2.conn.execute("SELECT status, records_saved FROM harvested_datasets").fetchone()
    assert (status, saved) == ("HARVESTED", 1)
    # presence now matches the physical corpus (derived cache reconciled)
    assert db2.lookup_category_occurrence(_sha(CODE_A), "python") is not None
    db2.close()


if __name__ == "__main__":
    raise SystemExit("Run via pytest")
