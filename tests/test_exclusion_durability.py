"""HARDEN-1 regression tests: exclusion-ledger durability at the view
materialization boundary.

Before HARDEN-1, `_compact_category` rebuilt train/eval (and the derived
revised/presence surfaces) from ALL corpus staging and never consulted the
`retired_sources` / `deferred_sources` ledgers: a future harvest pass or the
`--revise` reintegration (which ends in the same compaction) could
RE-MATERIALIZE rows the operator had excluded. These tests pin the repair:

1. Compaction loads the retired/deferred (dataset, category) sets for the
   compacted category ONCE and drops those staging records BEFORE content
   dedup, canonical split ownership, presence-row building and the atomic
   view writes. Excluded rows are absent from train/eval/revised; the
   presence ledger holds no excluded row; content_index / canonical_owner
   gain no claim for excluded content; staging/sidecars are untouched.
2. Filter POSITION is pinned: an excluded exact-content duplicate staged
   ahead of the normal record must not consume the dedup slot — the normal
   row still materializes under its own dataset (this is the pre-fix
   regression proof: pre-fix the excluded row claims the slot AND the
   view).
3. Scope is exactly (dataset, category): retirement in one category never
   excludes the same dataset in another.
4. The exclusion sets are read once per compaction (one list call per
   ledger, scoped to the category); the ledgers themselves are never
   mutated by compaction.
5. `--revise` reintegration (CLI boundary): a revised record staged for a
   retired source survives in staging but is never materialized into
   train/eval/revised by the end-of-pass compaction; the ledger stands.
6. Idempotency: a second compaction is byte-stable across every view and
   leaves staging/ledgers/state tables untouched.
7. Valid-gate fixture (hand-crafted pinned contributors): after a CLI
   retirement + a re-compaction, --export-check exits 0, the excluded
   dataset is NOT a contributor and no view failures are recorded; the
   report surfaces the retirement (no gate weakening).
8. With empty ledgers the non-excluded semantics are unchanged: NEAR-2
   canonical ownership, exact dedup and record preservation still hold.

Every case here fails against the pre-fix module (6e038eb) for the RIGHT
reason — compaction re-materializes the excluded row — except the
deliberately ledger-empty pin 8. No network access; doubles are mirrored
from the existing suites, never imported across test files.
"""

import json
import sys
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Dict, List, Optional

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import gemma_dataset_harvester as gh
from gemma_dataset_harvester import HarvesterStateDB

# ---------------------------------------------------------------- fixtures

HOLDOUT_RATIO = 0.25

CODE_A = "def alpha(x):\n    return x + 1\n"
CODE_B = "def beta(x):\n    return x + 2\n"
CODE_C = "def gamma(x):\n    return x + 3\n"

NOTE = "upstream unverifiable; HARDEN-1 durability fixture"
BY = "Jason Cheers (operator, owner)"


def _rec(code: str, dataset: str) -> Dict[str, Any]:
    return {
        "source_dataset": dataset,
        "full_code": code,
        "sha": "sha1",
        "harvested_at": "2026-11-30T00:00:00+00:00",
    }


def _stage(out: Path, dataset_id: str, sha: str, records: List[Dict[str, Any]]) -> Path:
    staging = out / "staging"
    staging.mkdir(parents=True, exist_ok=True)
    path = staging / f"{gh._staging_stem(dataset_id)}@{sha}.jsonl"
    gh._atomic_write_jsonl(path, records)
    return path


def _read(path: Path) -> List[Dict[str, Any]]:
    return gh._read_jsonl(path) if path.exists() else []


def _retire(db: HarvesterStateDB, dataset_id: str, category: str) -> None:
    db.set_retired_source(dataset_id, category, "sha1", 1, 0, BY, NOTE)


def _defer(db: HarvesterStateDB, dataset_id: str, category: str) -> None:
    db.set_deferred_source(
        dataset_id, category, "sha1", 1, 0,
        f"{category}/deferred/{dataset_id.replace('/', '_')}@sha1.jsonl",
        "0" * 64, 128, None, BY, NOTE, "2026-12-05T00:00:00+00:00",
        gh.DEFER_STATUS_PENDING,
    )


def _presence(db: HarvesterStateDB, category: str) -> List[tuple]:
    return db.conn.execute(
        "SELECT content_sha256, first_source_dataset FROM content_category"
        " WHERE category=? ORDER BY content_sha256, first_source_dataset",
        (category,),
    ).fetchall()


def _dump(db: HarvesterStateDB, table: str) -> List[tuple]:
    return sorted(db.conn.execute(f"SELECT * FROM {table}").fetchall())


# ==================== 1. compaction filters both ledgers (pre-fix proof)


def test_compaction_excludes_retired_and_deferred_sources(tmp_path):
    """The load-bearing case: a staging set with one retired, one deferred
    and one normal source materializes ONLY the normal source. Excluded
    rows are absent from train/eval/revised and from the presence ledger;
    no split/canonical claim is created for excluded content; the staging
    files survive byte-for-byte (the ruling stands, the bytes remain)."""
    out = tmp_path / "python"
    p_a = _stage(out, "org/retired", "sha1", [_rec(CODE_A, "org/retired")])
    p_b = _stage(out, "org/deferred", "sha1", [_rec(CODE_B, "org/deferred")])
    p_c = _stage(out, "org/normal", "sha1", [_rec(CODE_C, "org/normal")])
    staging_bytes = {p: p.read_bytes() for p in (p_a, p_b, p_c)}

    db = HarvesterStateDB(str(tmp_path / "state.db"))
    _retire(db, "org/retired", "python")
    _defer(db, "org/deferred", "python")

    gh._compact_category(out, "python", db, HOLDOUT_RATIO)
    train, ev = _read(out / "train.jsonl"), _read(out / "eval.jsonl")

    materialized = train + ev
    assert [r["source_dataset"] for r in materialized] == ["org/normal"]
    assert [r["full_code"] for r in materialized] == [CODE_C]
    assert _read(out / "revised.jsonl") == []

    # presence ledger rebuilt WITHOUT the excluded rows
    assert _presence(db, "python") == [(gh._record_content_sha(_rec(CODE_C, "org/normal")), "org/normal")]

    # no canonical/split claim was ever taken for excluded content
    assert db.lookup_content(gh._content_sha256(CODE_A)) is None
    assert db.lookup_content(gh._content_sha256(CODE_B)) is None
    assert db.lookup_canonical_owner(gh._canonical_content_key(CODE_A)) is None
    assert db.lookup_canonical_owner(gh._canonical_content_key(CODE_B)) is None

    # staging untouched byte-for-byte
    for p in (p_a, p_b, p_c):
        assert p.read_bytes() == staging_bytes[p]

    # ledgers untouched by compaction
    assert [row["dataset_id"] for row in db.list_retired_sources()] == ["org/retired"]
    assert [row["dataset_id"] for row in db.list_deferred_sources()] == ["org/deferred"]
    db.close()


def test_excluded_duplicate_does_not_consume_dedup_slot(tmp_path):
    """Filter-position pin (pre-fix regression proof #2): the excluded
    record is staged FIRST in the same corpus file with the identical
    exact content. Pre-fix it claims the dedup slot and materializes under
    its own dataset id, dropping the normal row. Post-fix the exclusion
    runs before dedup: the normal record survives, owns the slot, the
    split claim and the presence row."""
    out = tmp_path / "python"
    _stage(out, "org/normal", "sha1", [
        _rec(CODE_A, "org/retired"),   # excluded dataset, first-seen
        _rec(CODE_A, "org/normal"),    # same content, must survive
    ])
    db = HarvesterStateDB(str(tmp_path / "state.db"))
    _retire(db, "org/retired", "python")

    gh._compact_category(out, "python", db, HOLDOUT_RATIO)
    train, ev = _read(out / "train.jsonl"), _read(out / "eval.jsonl")

    assert len(train) + len(ev) == 1
    assert (train + ev)[0]["source_dataset"] == "org/normal"
    assert db.lookup_content(gh._content_sha256(CODE_A))["first_source_dataset"] == "org/normal"
    assert (
        db.lookup_canonical_owner(gh._canonical_content_key(CODE_A))
        == gh._content_sha256(CODE_A)
    )
    assert _presence(db, "python") == [(gh._content_sha256(CODE_A), "org/normal")]
    db.close()


# ============================== 2. scope is exactly (dataset, category)


def test_exclusion_scoped_to_dataset_category(tmp_path):
    """Retirement in one category never excludes the dataset elsewhere:
    the same (dataset, content) staged under physics (retired) and
    chemistry (clean) materializes only out of physics; chemistry keeps
    the dataset, its presence row and its split claim."""
    db = HarvesterStateDB(str(tmp_path / "state.db"))

    phys = tmp_path / "physics"
    chem = tmp_path / "chemistry"
    _stage(phys, "org/duo", "sha1", [_rec(CODE_A, "org/duo")])
    _stage(chem, "org/duo", "sha1", [_rec(CODE_B, "org/duo")])
    _retire(db, "org/duo", "physics")

    gh._compact_category(phys, "physics", db, HOLDOUT_RATIO)
    gh._compact_category(chem, "chemistry", db, HOLDOUT_RATIO)

    assert _read(phys / "train.jsonl") + _read(phys / "eval.jsonl") == []
    assert _presence(db, "physics") == []
    chem_rows = _read(chem / "train.jsonl") + _read(chem / "eval.jsonl")
    assert [r["full_code"] for r in chem_rows] == [CODE_B]
    assert _presence(db, "chemistry") == [(gh._content_sha256(CODE_B), "org/duo")]

    # deferral scoping behaves identically (fresh db per category pair)
    db2 = HarvesterStateDB(str(tmp_path / "state2.db"))
    phys2, chem2 = tmp_path / "p2", tmp_path / "c2"
    _stage(phys2, "org/late", "sha1", [_rec(CODE_A, "org/late")])
    _stage(chem2, "org/late", "sha1", [_rec(CODE_B, "org/late")])
    _defer(db2, "org/late", "physics")
    gh._compact_category(phys2, "physics", db2, HOLDOUT_RATIO)
    gh._compact_category(chem2, "chemistry", db2, HOLDOUT_RATIO)
    assert _read(phys2 / "train.jsonl") + _read(phys2 / "eval.jsonl") == []
    assert len(_read(chem2 / "train.jsonl") + _read(chem2 / "eval.jsonl")) == 1
    db.close()
    db2.close()


# ===================== 3. one read per compaction; ledgers read-only


def test_exclusion_sets_read_once_and_ledgers_not_mutated(tmp_path):
    """Criterion 4 (pre-fix regression proof on the call shape): the two
    ledger reads happen exactly once per compaction — scoped to the
    compacted category — never per record; compaction writes nothing to
    either ledger table."""
    out = tmp_path / "python"
    _stage(out, "org/retired", "sha1", [_rec(CODE_A, "org/retired")])
    _stage(out, "org/deferred", "sha1", [_rec(CODE_B, "org/deferred")])
    _stage(out, "org/normal", "sha1", [_rec(CODE_C, "org/normal")])
    db = HarvesterStateDB(str(tmp_path / "state.db"))
    _retire(db, "org/retired", "python")
    _defer(db, "org/deferred", "python")

    calls: List[tuple] = []
    real_retired = db.list_retired_sources
    real_deferred = db.list_deferred_sources

    def spy_retired(categories=None):
        calls.append(("retired", categories))
        return real_retired(categories)

    def spy_deferred(categories=None):
        calls.append(("deferred", categories))
        return real_deferred(categories)

    db.list_retired_sources = spy_retired  # type: ignore[method-assign]
    db.list_deferred_sources = spy_deferred  # type: ignore[method-assign]

    before = (_dump(db, "retired_sources"), _dump(db, "deferred_sources"))
    gh._compact_category(out, "python", db, HOLDOUT_RATIO)
    after = (_dump(db, "retired_sources"), _dump(db, "deferred_sources"))

    assert calls == [("retired", ["python"]), ("deferred", ["python"])]
    assert before == after
    # the exclusion actually took effect in this same compaction
    assert [r["source_dataset"] for r in _read(out / "train.jsonl") + _read(out / "eval.jsonl")] == ["org/normal"]
    db.close()


# ==================================== 4. idempotent second compaction


def test_second_compaction_byte_stable_with_exclusions(tmp_path):
    """Criterion 5: with exclusions standing, a second compaction leaves
    every view byte-identical, keeps the presence rows and the ledger /
    ownership tables stable, and never re-materializes the excluded
    records (pre-fix proof: both compactions re-materialize them, but the
    views must not contain them AT ALL)."""
    out = tmp_path / "python"
    p_a = _stage(out, "org/retired", "sha1", [_rec(CODE_A, "org/retired")])
    p_b = _stage(out, "org/deferred", "sha1", [_rec(CODE_B, "org/deferred")])
    _stage(out, "org/normal", "sha1", [_rec(CODE_C, "org/normal")])
    db = HarvesterStateDB(str(tmp_path / "state.db"))
    _retire(db, "org/retired", "python")
    _defer(db, "org/deferred", "python")

    gh._compact_category(out, "python", db, HOLDOUT_RATIO)
    snap = {
        name: (out / name).read_bytes()
        for name in ("train.jsonl", "eval.jsonl", "revised.jsonl", "quarantine.jsonl")
    }
    presence1 = _presence(db, "python")
    ledgers1 = (_dump(db, "retired_sources"), _dump(db, "deferred_sources"))
    owners1 = _dump(db, "canonical_owner")
    claims1 = _dump(db, "content_index")
    staging1 = (p_a.read_bytes(), p_b.read_bytes())

    gh._compact_category(out, "python", db, HOLDOUT_RATIO)
    for name, blob in snap.items():
        assert (out / name).read_bytes() == blob, f"view {name} not byte-stable"
    assert _presence(db, "python") == presence1
    assert (_dump(db, "retired_sources"), _dump(db, "deferred_sources")) == ledgers1
    assert _dump(db, "canonical_owner") == owners1
    assert _dump(db, "content_index") == claims1
    assert (p_a.read_bytes(), p_b.read_bytes()) == staging1
    # excluded content absent from every derived view (pre-fix: present)
    assert b"org/retired" not in snap["train.jsonl"] + snap["eval.jsonl"]
    assert b"org/deferred" not in snap["train.jsonl"] + snap["eval.jsonl"]
    db.close()


# ============================ 5. --revise reintegration (CLI boundary)


@dataclass
class _Card:
    license: Any = None


@dataclass
class _DS:
    id: str
    sha: str
    last_modified: str
    gated: bool = False
    license: Any = None
    card_data: Any = None


class _API:
    """hub-1.x-shaped double (mirrored from the R-6 suite): one rank source."""

    def __init__(self, items: List[_DS]):
        self.items = items

    def list_datasets(self, search: Any = None, sort: Any = None, limit: Any = None,
                      expand: Optional[List[str]] = None) -> List[_DS]:
        return self.items if sort == "downloads" else []


# Stale/fixable pair + one unfixable remainder + a fresh normal dataset —
# the R-6 queue shapes (staged form: normalize_row strips the code).
STALE_ITERITEMS = "def legacy(df):\n    return list(df.iteritems())"
REVISED_ITERITEMS = "def legacy(df):\n    return list(df.items())"
STALE_NPBOOL = "import numpy as np\n\n\ndef flag(x):\n    return np.bool(x)"
STALE_REVISED_BUT_BROKEN = "x = 1 = 2\nv = np.bool"
FRESH_CODE = "def add(a, b):\n    \"\"\"Add two numbers.\"\"\"\n    return a + b"

QA_MAP = {
    "accept": True,
    "reason": "code column",
    "header_col": None,
    "target_col": "content",
    "test_col": None,
    "is_raw_code_file": False,
}


def _rows(*codes: str) -> List[Dict[str, Any]]:
    return [{"prompt": f"implement {i}", "content": code} for i, code in enumerate(codes)]


def _revise_harness(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> str:
    """One full harvest pass (doubles, no network) staging a queue under
    org/stale-mix and a clean corpus row under org/fresh; returns the
    config path."""
    cfg = {
        "top_k": 5,
        "max_samples_per_dataset": 50,
        "eval_holdout_ratio": HOLDOUT_RATIO,
        "output_dir": str(tmp_path / "out-rev"),
        "state_db": str(tmp_path / "state-rev.db"),
        "license_missing_policy": "allow",
        "license_allowlist": ["mit"],
        "local_llm": {"model": "m", "base_url": "http://127.0.0.1:9/v1", "api_key": "k"},
    }
    doc = {"harvester": cfg, "categories": {"python": {"search_query": "python code", "modality": "code"}}}
    cfg_path = tmp_path / "cfg-rev.yaml"
    cfg_path.write_text(json.dumps(doc), encoding="utf-8")

    items = [
        _DS("org/stale-mix", "sha1", "2026-01-01", card_data=_Card("mit")),
        _DS("org/fresh", "sha1", "2026-01-01", card_data=_Card("mit")),
    ]
    streams = {
        "org/stale-mix": _rows(STALE_ITERITEMS, STALE_NPBOOL, STALE_REVISED_BUT_BROKEN),
        "org/fresh": _rows(FRESH_CODE),
    }
    monkeypatch.setattr(gh, "HfApi", lambda: _API(items))
    monkeypatch.setattr(
        gh, "hf_load_dataset",
        lambda ds_id, split="train", streaming=True: iter(list(streams[ds_id])),
    )
    monkeypatch.setattr(gh, "ask_gemma_schema_map", lambda **kwargs: dict(QA_MAP))
    assert gh.run(["--config", str(cfg_path)]) == 0
    return str(cfg_path)


def test_revise_reintegration_of_excluded_source_is_not_materialized(tmp_path, monkeypatch):
    """Criterion 2 (pre-fix regression proof, full CLI boundary): retire
    the queue's dataset, then --revise. The reintegration still stages the
    revised records (staging/sidecars are not deleted), but the
    end-of-pass compaction keeps them out of train/eval/revised and out of
    the presence rebuild; the non-excluded dataset materializes normally;
    the ledger row is untouched by the pass."""
    cfg_path = _revise_harness(tmp_path, monkeypatch)
    out = tmp_path / "out-rev" / "python"

    assert gh.run([
        "--config", cfg_path, "--retire-source", "org/stale-mix",
        "--retire-note", NOTE, "--retired-by", BY, "--category", "python",
    ]) == 0

    db = HarvesterStateDB(str(tmp_path / "state-rev.db"))
    ledger_before = _dump(db, "retired_sources")
    db.close()

    assert gh.run(["--config", cfg_path, "--revise"]) == 0

    train, ev = _read(out / "train.jsonl"), _read(out / "eval.jsonl")
    corpus_rows = train + ev
    # nothing from the retired dataset reached any materialized view
    assert [r for r in corpus_rows if r.get("source_dataset") == "org/stale-mix"] == []
    assert [r for r in _read(out / "revised.jsonl") if r.get("source_dataset") == "org/stale-mix"] == []
    # the fresh, non-excluded dataset is materialized unchanged
    assert FRESH_CODE in [r["full_code"] for r in corpus_rows]

    # the reintegrated revised records SURVIVE in corpus staging (never
    # deleted by the lever or the exclusion)
    staged = _read(out / "staging" / f"{gh._staging_stem('org/stale-mix')}@sha1.jsonl")
    assert REVISED_ITERITEMS in [r["full_code"] for r in staged]
    assert any("revision_log" in r for r in staged)

    db = HarvesterStateDB(str(tmp_path / "state-rev.db"))
    assert _dump(db, "retired_sources") == ledger_before
    assert _presence(db, "python") == [
        (gh._content_sha256(FRESH_CODE), "org/fresh")
    ]
    db.close()


# ============================== 6. valid-gate fixture through the CLI


def _gate_config(root: Path, out_root: Path, db_path: Path) -> Path:
    p = root / "cfg_gate.yaml"
    p.write_text(
        "harvester:\n  top_k: 5\n  max_samples_per_dataset: 50\n"
        "  eval_holdout_ratio: 0.1\n"
        f'  output_dir: "{out_root.as_posix()}"\n'
        f'  state_db: "{db_path.as_posix()}"\n'
        '  local_llm:\n    model: "m"\n    base_url: "http://127.0.0.1:1/v1"\n'
        '    api_key: "k"\n  license_allowlist:\n    - "mit"\n'
        "categories:\n  physics:\n    search_query: \"physics code\"\n    modality: \"text\"\n",
        encoding="utf-8",
    )
    return p


def _stage_valid_contributor(cat_dir: Path, db: HarvesterStateDB, ds_id: str,
                             sha: str, staged: List[Dict[str, Any]]) -> None:
    """A fully VALID gate contributor (shape mirrored from the
    SRC-RETIRE-1 suite): corpus staging + pinned provenance sidecar bound
    to the staged bytes + state row with a recorded split."""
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
            "written_at": "2026-12-05T00:00:00+00:00",
        },
    )
    db.record_result(ds_id, cat_dir.name, "downloads", sha, "2026-01-01",
                     "HARVESTED", records_saved=len(staged),
                     schema_map={"split": "train"}, license="mit")


def test_valid_gate_stays_clean_after_retirement_recompaction(tmp_path):
    """Criterion 5 + 7 (gate side; pre-fix regression proof): two valid
    pinned contributors are compacted into the views; --retire-source
    removes one; a following compaction (the harvest-start heal) must NOT
    re-materialize it; --export-check then exits 0 with the retired
    dataset absent from the contributors, no view failures, and the
    retirement surfaced in the report's retired_sources section."""
    out_root = tmp_path / "out-gate"
    db_path = tmp_path / "state-gate.db"
    cat_dir = out_root / "physics"
    db = HarvesterStateDB(str(db_path))
    _stage_valid_contributor(cat_dir, db, "org/clean", "sha1", [_rec(CODE_C, "org/clean")])
    _stage_valid_contributor(cat_dir, db, "org/ghost", "sha1", [_rec(CODE_A, "org/ghost")])
    gh._compact_category(cat_dir, "physics", db, 0.1)
    assert len(_read(cat_dir / "train.jsonl") + _read(cat_dir / "eval.jsonl")) == 2
    db.close()

    cfg_path = _gate_config(tmp_path, out_root, db_path)
    assert gh.run([
        "--config", str(cfg_path), "--retire-source", "org/ghost",
        "--retire-note", NOTE, "--retired-by", BY, "--category", "physics",
    ]) == 0

    # a future compaction rebuilds the views but now filters ledgered
    # (dataset, category) rows at gemma_dataset_harvester.py:4042-4043:
    # the retired row never comes back (pre-fix it did — the defect).
    db = HarvesterStateDB(str(db_path))
    gh._compact_category(cat_dir, "physics", db, 0.1)
    rows = _read(cat_dir / "train.jsonl") + _read(cat_dir / "eval.jsonl")
    assert [r["source_dataset"] for r in rows] == ["org/clean"]
    db.close()

    assert gh.run(["--config", str(cfg_path), "--export-check"]) == 0
    report = json.loads((out_root / "export_gate_report.json").read_text(encoding="utf-8"))
    assert report.get("view_failures_total", 0) == 0
    contributors = {e["dataset_id"] for e in report["categories"]["physics"]["contributors"]}
    assert contributors == {"org/clean"}
    assert report["contributors_blocked"] == 0
    assert [(e["dataset_id"], e["category"]) for e in report["retired_sources"]] == [("org/ghost", "physics")]


# ================== 7. empty-ledger behavior unchanged (NEAR-2 intact)


def test_empty_ledgers_keep_existing_semantics(tmp_path):
    """Criterion 6 (the no-weakening pin this file needs): with both
    ledgers empty, compaction is exactly the pre-HARDEN-1 materializer —
    formatting variants follow the first-seen canonical owner's split, no
    record is deleted, exact dedup collapses identical content, and a
    second compaction is byte-stable."""
    out = tmp_path / "python"
    variant = "  " + CODE_A  # same canonical key, opposite raw holdout bucket
    _stage(out, "org/one", "sha1", [_rec(CODE_A, "org/one"), _rec(variant, "org/two"),
                                    _rec(CODE_C, "org/three"), _rec(CODE_C, "org/four")])
    db = HarvesterStateDB(str(tmp_path / "state.db"))
    gh._compact_category(out, "python", db, HOLDOUT_RATIO)
    train, ev = _read(out / "train.jsonl"), _read(out / "eval.jsonl")
    # CODE_C staged twice under two datasets -> exact dedup keeps one
    assert len(train) + len(ev) == 3
    sides = {r["full_code"]: ("train" if r in train else "eval") for r in train + ev}
    assert sides[CODE_A] == sides[variant]
    assert db.lookup_canonical_owner(gh._canonical_content_key(CODE_A)) == gh._content_sha256(CODE_A)

    before = ((out / "train.jsonl").read_bytes(), (out / "eval.jsonl").read_bytes())
    gh._compact_category(out, "python", db, HOLDOUT_RATIO)
    assert (out / "train.jsonl").read_bytes() == before[0]
    assert (out / "eval.jsonl").read_bytes() == before[1]
    db.close()


# =============================== 8. version/schema pins follow the bump


def test_hardening_version_and_schema_pins(tmp_path):
    """Criterion 7: HARVESTER_VERSION is the exec1b1 marker; SCHEMA_VERSION is
    11 (TOMB-1 adds the request_tombstones table; HARDEN-1/2 add no table —
    HARDEN-1 reads the two v9/v10 ledgers, HARDEN-2 reorders the deferral
    writes and recovers the deferred_sources row from orphan provenance)."""
    assert gh.HARVESTER_VERSION == "0.9.0-exec1b1"
    assert gh.SCHEMA_VERSION == 11
    db = HarvesterStateDB(str(tmp_path / "pin.db"))
    assert db.conn.execute("PRAGMA user_version").fetchone()[0] == 11
    tables = {row[0] for row in db.conn.execute("SELECT name FROM sqlite_master WHERE type='table'")}
    assert {"retired_sources", "deferred_sources"} <= tables
    db.close()
