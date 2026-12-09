"""QAQC HANDOFF-1 iter1 — INDEPENDENT E3 byte-identity probe (offline).

Written by QAQC from scratch (not the coder's probe_e3.py). Drives the tree
at <tree_root> twice, both OFFLINE:

  Part A: gh.run(["--config", ...]) end-to-end with a fake HfApi whose
          list_datasets records the exact (search, sort, limit, expand) call
          sequence; fake hf_load_dataset + fake ask_gemma_schema_map.
  Part B: gh.harvest_category(...) DIRECTLY with a spy DatasetSource whose
          discover() returns a fixed candidate list; records the order the
          plans loop opens streams, the returned summary (incl. whether the
          key "discovery_filtered" exists), and the state-DB rows.

Usage: python HANDOFF-1_iter1_qa_e3_probe.py <tree_root> <out_json> <work_root>
"""
import json
import logging
import sqlite3
import sys
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Dict, List

TREE = Path(sys.argv[1]).resolve()
OUT = Path(sys.argv[2]).resolve()
WORK = Path(sys.argv[3]).resolve()
sys.path.insert(0, str(TREE))
import gemma_dataset_harvester as gh  # noqa: E402

VOLATILE = {"generated_at", "updated_at", "harvested_at", "next_eligible_at", "first_seen_at"}


def strip_volatile(v: Any) -> Any:
    if isinstance(v, dict):
        return {k: strip_volatile(v[k]) for k in sorted(v) if k not in VOLATILE}
    if isinstance(v, list):
        return [strip_volatile(x) for x in v]
    return v


@dataclass
class Card:
    license: Any = None


@dataclass
class DS:
    id: str
    sha: str
    last_modified: str = "2026-02-02"
    gated: bool = False
    card_data: Any = None
    tags: Any = None


# QAQC's OWN catalog (differs from the coder's): includes a no-tags dataset,
# a modality:3d, an mmlu variant, a taskNNN variant, a gated one, and two
# candidates sharing content (dup path).
CATALOG = [
    DS("zeta-org/three-d-showcase", "sha-3d", card_data=Card("mit"),
       tags=["modality:3d", "size_categories:10K<n<100K"]),
    DS("camel-ai/physics", "sha-camel", card_data=Card("mit"),
       tags=["task_categories:text-generation", "language:en"]),          # no modality tag
    DS("nvidia/PhysicsNeMo", "sha-nemo", card_data=Card("apache-2.0")),    # NO tags at all
    DS("joey234/mmlu-physics-neg", "sha-mmlu", card_data=Card("mit"),
       tags=["modality:text", "size_categories:n<1K"]),
    DS("Lots-of-LoRAs/task695_physics_easy", "sha-lora", card_data=Card("mit"),
       tags=["modality:text", "size_categories:n<1K"]),
    DS("acme/textbook-physics", "sha-text", card_data=Card("mit"),
       tags=["modality:text", "size_categories:1M<n<10M"]),
    DS("acme/gated-lab-notes", "sha-gated", gated=True, card_data=Card("mit"),
       tags=["modality:text"]),
]
CONTENT = {
    "sha-3d": "C3D", "sha-camel": "SHARED", "sha-nemo": "NEMO",
    "sha-mmlu": "SHARED", "sha-lora": "LORA", "sha-text": "TEXT", "sha-gated": "GATED",
}


class FakeApi:
    def __init__(self, items):
        self.items = items
        self.calls: List[Dict[str, Any]] = []

    def list_datasets(self, search=None, sort=None, limit=None, expand=None, **kw):
        self.calls.append({
            "search": search, "sort": sort, "limit": limit,
            "expand": list(expand) if expand is not None else None,
        })
        return list(self.items)


VALID_MAP = {
    "accept": True, "reason": "ok", "header_col": None, "target_col": "content",
    "test_col": None, "is_raw_code_file": False,
}


def fake_loader(ds_id, split="train", streaming=True, **kw):
    sha = next(d.sha for d in CATALOG if d.id == ds_id)
    return iter([{"content": CONTENT[sha], "extra": 1}])


class SpySource:
    """DatasetSource double: discover() returns a FIXED candidate list;
    open_stream records the plans-loop entry order."""
    provider = "huggingface"

    def __init__(self, candidates):
        self.candidates = candidates
        self.discover_calls: List[Any] = []
        self.stream_order: List[str] = []
        self.license_calls: List[str] = []

    def discover(self, search_query, top_k, errors_out=None, workers=None):
        self.discover_calls.append({"q": search_query, "top_k": top_k})
        return list(self.candidates)

    def open_stream(self, ds_id, split="train", config=None, revision=None, pin_report=None):
        self.stream_order.append(ds_id)
        if pin_report is not None:
            pin_report["pinned"] = bool(revision)
        sha = next(d.sha for d in CATALOG if d.id == ds_id)
        return iter([{"content": CONTENT[sha]}]), "train", None

    def extract_license(self, ds_info):
        self.license_calls.append(ds_info.id)
        return getattr(getattr(ds_info, "card_data", None), "license", None)


def state_rows(db_path):
    conn = sqlite3.connect(str(db_path))
    rows = [list(r) for r in conn.execute(
        "SELECT dataset_id, category, rank_source, sha, status, records_saved, license"
        " FROM harvested_datasets ORDER BY dataset_id, category")]
    conn.close()
    return rows


def part_a(work: Path) -> Dict[str, Any]:
    work.mkdir(parents=True, exist_ok=True)
    cfg = {
        "harvester": {
            "top_k": 4, "max_samples_per_dataset": 50, "eval_holdout_ratio": 0.25,
            "output_dir": str(work / "out"), "state_db": str(work / "state.db"),
            "license_allowlist": ["mit", "apache-2.0"], "license_missing_policy": "allow",
            "local_llm": {"model": "m", "base_url": "http://127.0.0.1:9/v1", "api_key": "k"},
        },
        "categories": {"physics": {"search_query": "physics", "modality": "science_qa"}},
    }
    cfg_path = work / "categories.yaml"
    cfg_path.write_text(json.dumps(cfg), encoding="utf-8")
    api = FakeApi(CATALOG)
    gh.HfApi = lambda: api
    gh.hf_load_dataset = fake_loader
    gh.ask_gemma_schema_map = lambda **kw: dict(VALID_MAP)
    rc = gh.run(["--config", str(cfg_path)])
    manifest = json.loads((work / "out" / "harvest_manifest.json").read_text(encoding="utf-8"))
    staging = sorted(p.relative_to(work / "out").as_posix()
                     for p in (work / "out" / "physics" / "staging").glob("*"))
    views = {}
    for name in ("train", "eval", "quarantine", "revised"):
        p = work / "out" / "physics" / f"{name}.jsonl"
        ids = []
        if p.exists():
            for line in p.read_text(encoding="utf-8").splitlines():
                if line.strip():
                    ids.append(json.loads(line).get("source_dataset"))
        views[name] = ids
    return {
        "rc": rc,
        "api_calls": api.calls,
        "manifest_categories": strip_volatile(manifest.get("categories")),
        "manifest_datasets": strip_volatile(manifest.get("datasets")),
        "staging": staging,
        "views": views,
        "state_rows": state_rows(work / "state.db"),
    }


def part_b(work: Path) -> Dict[str, Any]:
    work.mkdir(parents=True, exist_ok=True)
    global_cfg = {
        "output_dir": str(work / "out"), "state_db": str(work / "state.db"),
        "max_samples_per_dataset": 50, "eval_holdout_ratio": 0.25,
        "license_allowlist": ["mit", "apache-2.0"], "license_missing_policy": "allow",
        "local_llm": {"model": "m", "base_url": "http://127.0.0.1:9/v1", "api_key": "k"},
        "top_k": 4,
    }
    cat_cfg = {"search_query": "physics", "modality": "science_qa"}
    candidates = list(zip(
        ["downloads", "likes", "trending_score", "downloads", "likes", "downloads", "likes"],
        CATALOG,
    ))
    spy = SpySource(candidates)
    gh.ask_gemma_schema_map = lambda **kw: dict(VALID_MAP)
    db = gh.HarvesterStateDB(str(work / "state.db"))
    summary = gh.harvest_category(
        "physics", cat_cfg, global_cfg, api=FakeApi(CATALOG), state_db=db,
        source=spy, workers=1, llm_timeout=5,
    )
    db.conn.close()
    return {
        "discover_calls": spy.discover_calls,
        "discovered_ids": [ds.id for _, ds in candidates],
        "plans_stream_order": spy.stream_order,
        "license_check_order": spy.license_calls,
        "summary_keys": sorted(summary.keys()),
        "discovery_filtered_present": "discovery_filtered" in summary,
        "summary": strip_volatile(summary),
        "state_rows": state_rows(work / "state.db"),
    }


def main() -> int:
    logging.disable(logging.CRITICAL)
    snap = {
        "module_file": str(Path(gh.__file__).resolve()),
        "expand_tuple": list(getattr(gh, "_LICENSE_EXPAND_PROPERTIES", ())),
        "has_discovery_filter_param": "discovery_filter" in gh.harvest_category.__code__.co_varnames,
        "part_a_run": part_a(WORK / "a"),
        "part_b_direct": part_b(WORK / "b"),
    }
    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text(json.dumps(snap, indent=2, sort_keys=True, default=str), encoding="utf-8")
    print(json.dumps({"out": str(OUT), "rc_a": snap["part_a_run"]["rc"]}))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
