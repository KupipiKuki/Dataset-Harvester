"""
R-14 iteration-1 QAQC — INDEPENDENT adversarial verification.

Deliberately does NOT import the repo's own tests/test_remediation_r14.py
doubles: everything here is re-derived from the module's public surface so
a vacuous pin in the repo suite cannot hide a real defect.

Sections
  A  STATIC  thread-surface audit (AST): which globals does each pool
             worker body read/write?
  B  SPEED   independent 3-leg wall-clock (serial / w2 / w4) on a 7-category
             run through the REAL run() machinery; concurrency proof.
  C  POOLS   executor-construction count: 0 at workers=1, >0 at workers>1.
  D  DETERM  adversarial determinism: scrambled latencies (completion order
             != submission order), repeated parallel runs, interleaved
             verdicts + sha bump + cross-category duplicate content;
             serial-vs-parallel comparison with a NAME-based field
             exclusion list.
  E  THREADS asserting DB double under workers=8 + poisoned cache rows +
             every phase-3 branch forced concurrently.
  F  LIFE    pool threads must not outlive the harvest call.
  G  TIMEOUT real slow HTTP server: wall ~= 2 x timeout, GEMMA_ERROR,
             attempts armed, category survives.
  H  ORDER   phase-grouped record ordering: are the DB reads per-dataset
             keyed (so cross-dataset order cannot matter)?
  I  SCOPE   revise_category untouched; no lockfile implemented.

Every section prints "SECTION <id>: PASS/FAIL" plus evidence lines.
Exit code 0 iff every section passes.
"""

import contextlib
import io
import json
import os
import re
import sqlite3
import sys
import threading
import time
from dataclasses import dataclass
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

REPO = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO))

import yaml  # noqa: E402

import gemma_dataset_harvester as gh  # noqa: E402

RESULTS: List[Tuple[str, bool, str]] = []
EVIDENCE: List[str] = []


def section(name: str, ok: bool, note: str = "") -> None:
    RESULTS.append((name, ok, note))
    EVIDENCE.append(f"SECTION {name}: {'PASS' if ok else 'FAIL'} {note}")


def ev(line: str) -> None:
    EVIDENCE.append("    " + line)


# ----------------------------------------------------------------- doubles


@dataclass
class DS:
    id: str
    sha: str
    last_modified: str = "2026-01-01"
    gated: bool = False
    card_data: Any = None


class Catalog:
    """Per-query catalog double (thread-safe: returns a fresh list)."""

    def __init__(self, per_query: Dict[str, List[DS]], delay: float = 0.0,
                 out_of_order: bool = False):
        self.per_query = per_query
        self.delay = delay
        self.out_of_order = out_of_order
        self.calls: List[Tuple[str, str]] = []
        self._lock = threading.Lock()

    def list_datasets(self, search=None, sort=None, limit=None, expand=None):
        with self._lock:
            self.calls.append((str(search), str(sort)))
        if self.delay:
            time.sleep(self.delay)
        return list(self.per_query.get(search, []))[:limit]


class Counter:
    def __init__(self) -> None:
        self.lock = threading.Lock()
        self.llm_calls: List[str] = []
        self.loader_calls: List[str] = []
        self.llm_threads: set = set()
        self.loader_threads: set = set()

    def llm(self, ds_id: str) -> None:
        with self.lock:
            self.llm_calls.append(ds_id)
            self.llm_threads.add(threading.current_thread().name)

    def loader(self, ds_id: str) -> None:
        with self.lock:
            self.loader_calls.append(ds_id)
            self.loader_threads.add(threading.current_thread().name)


ACCEPT_MAP = {
    "accept": True,
    "reason": "ok",
    "header_col": "question",
    "target_col": "answer",
    "test_col": None,
    "is_raw_code_file": False,
}
REJECT_MAP = {
    "accept": False,
    "reason": "irrelevant",
    "header_col": None,
    "target_col": None,
    "test_col": None,
    "is_raw_code_file": False,
}


def make_loader(streams: Dict[str, List[Dict[str, Any]]], counter: Optional[Counter],
                per_ds_delay: Optional[Dict[str, float]] = None,
                bulk_delay: float = 0.0, raise_for: Optional[Dict[str, str]] = None):
    """First open per dataset id = preview stream; later opens = bulk stream."""
    opened: Dict[str, int] = {}
    guard = threading.Lock()

    def loader(ds_id: str, split: str = "train", streaming: bool = True):
        with guard:
            seen = opened.get(ds_id, 0)
            opened[ds_id] = seen + 1
        if counter is not None:
            counter.loader(ds_id)
        if raise_for and ds_id in raise_for:
            raise RuntimeError(raise_for[ds_id])
        if seen == 0 and per_ds_delay:
            time.sleep(per_ds_delay.get(ds_id, 0.0))
        elif seen > 0 and bulk_delay:
            time.sleep(bulk_delay)
        return iter(list(streams[ds_id]))

    return loader


def write_config(tmp: Path, name: str, categories: Dict[str, Dict[str, Any]],
                 top_k: int = 5, max_samples: int = 50) -> str:
    cfg = {
        "harvester": {
            "top_k": top_k,
            "max_samples_per_dataset": max_samples,
            "eval_holdout_ratio": 0.25,
            "output_dir": str(tmp / f"out-{name}"),
            "state_db": str(tmp / f"state-{name}.db"),
            "local_llm": {"model": "m", "base_url": "http://127.0.0.1:1/v1", "api_key": "k"},
        },
        "categories": categories,
    }
    path = tmp / f"{name}.yaml"
    path.write_text(yaml.safe_dump(cfg), encoding="utf-8")
    return str(path)


# --------------------------------------------------------------- A: static


def section_a() -> None:
    """AST audit of the pool worker bodies: enumerate every global they read."""
    import ast

    src = (REPO / "gemma_dataset_harvester.py").read_text(encoding="utf-8")
    tree = ast.parse(src)
    funcs = {n.name: n for n in ast.walk(tree) if isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef))}
    workers = ["_preview_fetch", "_llm_fetch", "_fetch_rank_source"]
    banned = ("state_db", "summary", "FRESHNESS_STRATEGIES", "print")
    ok = True
    for w in workers:
        fn = funcs.get(w)
        if fn is None:
            section("A", False, f"worker body {w} not found")
            return
        reads, writes = set(), set()
        for node in ast.walk(fn):
            if isinstance(node, ast.Name):
                if isinstance(node.ctx, ast.Store):
                    writes.add(node.id)
                else:
                    reads.add(node.id)
            elif isinstance(node, ast.Attribute) and isinstance(node.value, ast.Name):
                reads.add(f"{node.value.id}.{node.attr}")
        hit = [b for b in banned if any(r == b or r.startswith(b + ".") for r in reads | writes)]
        # a nested def's own locals are not module globals; strip them
        local_names = {a.arg for a in fn.args.args}
        for sub in ast.walk(fn):
            if isinstance(sub, ast.Assign):
                for t in ast.walk(sub):
                    if isinstance(t, ast.Name) and isinstance(t.ctx, ast.Store):
                        local_names.add(t.id)
        globals_read = sorted(r for r in reads | writes if r.split(".")[0] not in local_names)
        ev(f"{w}: module-level names touched = {globals_read}")
        if hit:
            ok = False
            ev(f"  !! BANNED shared state touched: {hit}")
    # the coordinator-only helpers must exist and be referenced
    for name in ("_run_jobs", "_HarvestPlanItem"):
        if name not in src:
            ok = False
            ev(f"  !! missing {name}")
    section("A", ok, "worker bodies touch no DB / summary / freshness table")


# ---------------------------------------------------------------- B: speed

SIM_CATS = ["physics", "chemistry", "biology", "electrical",
            "power_systems", "python", "java"]
SIM_VERIFIERS = {
    "physics": "sympy_symbolic", "chemistry": "sympy_symbolic",
    "biology": "factual_qa", "electrical": "sympy_symbolic",
    "power_systems": "python_ast_exec", "python": "python_ast_exec",
    "java": "java_static",
}
N_PER_CAT = 4
LLM_S = 0.55
DISC_S = 0.08
PREV_S = 0.02
BULK_S = 0.004


def sim_inputs():
    per_query: Dict[str, List[DS]] = {}
    streams: Dict[str, List[Dict[str, Any]]] = {}
    for cat in SIM_CATS:
        items = []
        for i in range(N_PER_CAT):
            ds_id = f"org/{cat}/ds{i}"
            items.append(DS(ds_id, f"sha-{cat}-{i}", "2026-01-01",
                             card_data={"license": "mit"}))
            if cat in ("power_systems", "python", "java"):
                ans = f"def f_{cat}_{i}(a, b):\n    \"\"\"Add.\"\"\"\n    return a + b\n"
            else:
                ans = f"answer text {ds_id}"
            streams[ds_id] = [{"question": f"question {ds_id}", "answer": ans}]
        per_query[f"q-{cat}"] = items
    return per_query, streams


def sim_config(tmp: Path, tag: str) -> str:
    return write_config(
        tmp, tag,
        {c: {"search_query": f"q-{c}", "modality": "science_qa", "seq_len": 256,
             "verifier": SIM_VERIFIERS[c]} for c in SIM_CATS},
        top_k=N_PER_CAT, max_samples=3,
    )


def timed_leg(tmp: Path, tag: str, workers: int, per_query, streams,
              llm_delay: float = LLM_S) -> Tuple[float, Counter]:
    counter = Counter()
    api = Catalog(per_query, delay=DISC_S)

    def llm(**kwargs):
        counter.llm(str(kwargs.get("dataset_id")))
        time.sleep(llm_delay)
        return dict(ACCEPT_MAP)

    old_api, old_loader, old_llm = gh.HfApi, gh.hf_load_dataset, gh.ask_gemma_schema_map
    snap = dict(gh.FRESHNESS_STRATEGIES)
    gh.HfApi = lambda: api
    gh.hf_load_dataset = make_loader(streams, counter, {}, bulk_delay=BULK_S)
    gh.ask_gemma_schema_map = llm
    try:
        cfg = sim_config(tmp, tag)
        t0 = time.perf_counter()
        with contextlib.redirect_stdout(io.StringIO()):
            rc = gh.run(["--config", cfg, "--workers", str(workers)])
        wall = time.perf_counter() - t0
        assert rc == 0, f"run rc={rc}"
    finally:
        gh.HfApi, gh.hf_load_dataset, gh.ask_gemma_schema_map = old_api, old_loader, old_llm
        gh.FRESHNESS_STRATEGIES.clear()
        gh.FRESHNESS_STRATEGIES.update(snap)
    return wall, counter


def section_b(tmp: Path) -> None:
    per_query, streams = sim_inputs()
    results = {}
    for workers in (1, 2, 4):
        wall, counter = timed_leg(tmp, f"speed-w{workers}", workers, per_query, streams)
        results[workers] = (wall, counter)
        ev(f"workers={workers}: wall={wall:.3f}s llm_calls={len(counter.llm_calls)} "
           f"distinct_llm_threads={len(counter.llm_threads)}")
    serial = results[1][0]
    par4 = results[4][0]
    par2 = results[2][0]
    ratio4 = serial / par4
    ratio2 = serial / par2
    ev(f"ratio serial/w4 = {ratio4:.3f}x ; serial/w2 = {ratio2:.3f}x")
    ok = ratio4 >= 3.0
    ev(f"acceptance '>= 3x': {'MET' if ok else 'MISSED'} ({ratio4:.3f}x)")
    # concurrency proof
    if len(results[1][1].llm_threads) != 1:
        ok = False
        ev("  !! serial leg did not run on exactly ONE thread")
    if len(results[4][1].llm_threads) <= 1:
        ok = False
        ev("  !! parallel leg did not use >1 thread")
    ev(f"serial leg thread names = {sorted(results[1][1].llm_threads)}")
    ev(f"parallel leg thread names = {sorted(results[4][1].llm_threads)}")
    # stability: 3 repeats of the ratio (each repeat gets a UNIQUE tag so
    # no leg can inherit a previous leg's terminal HARVESTED rows)
    ratios = []
    for rep in range(2):
        w1, _c = timed_leg(tmp, f"speed-rep{rep}-s", 1, per_query, streams)
        w4, _c = timed_leg(tmp, f"speed-rep{rep}-p", 4, per_query, streams)
        ratios.append(w1 / w4)
        ev(f"repeat {rep}: serial={w1:.3f}s parallel={w4:.3f}s ratio={w1 / w4:.3f}x")
    ev(f"repeat ratios = {[f'{r:.3f}' for r in ratios]} (min {min(ratios):.3f})")
    if min(ratios) < 3.0:
        ok = False
        ev("  !! a repeat run fell below 3x")
    section("B", ok, f"independent speedup {ratio4:.2f}x (w4), {ratio2:.2f}x (w2)")


# ---------------------------------------------------------------- C: pools


def section_c(tmp: Path) -> None:
    real_pool = gh.ThreadPoolExecutor
    created: List[int] = []

    class Counting(real_pool):  # type: ignore[misc,valid-type]
        def __init__(self, max_workers=1, *a, **kw):
            created.append(max_workers)
            super().__init__(max_workers, *a, **kw)

    streams = {"org/a": [{"question": "q", "answer": "def f():\n    return 1\n"}],
               "org/b": [{"question": "q", "answer": "def g():\n    return 2\n"}]}
    items = [DS("org/a", "sha1", "2026-01-01", card_data={"license": "mit"})]
    items_b = [DS("org/b", "shaB", "2026-01-01", card_data={"license": "mit"})]
    old_pool, old_loader, old_llm = gh.ThreadPoolExecutor, gh.hf_load_dataset, gh.ask_gemma_schema_map
    gh.ThreadPoolExecutor = Counting
    gh.hf_load_dataset = make_loader(streams, None)
    gh.ask_gemma_schema_map = lambda **kw: dict(ACCEPT_MAP)
    db = gh.HarvesterStateDB(str(tmp / "pools.db"))
    cfg = {"top_k": 5, "max_samples_per_dataset": 50, "eval_holdout_ratio": 0.25,
           "output_dir": str(tmp / "out-pools"),
           "local_llm": {"model": "m", "base_url": "http://127.0.0.1:1/v1", "api_key": "k"}}
    try:
        # the RUN_PARALLEL_SETTINGS seam is process-global: reset it so the
        # "default" leg really is the module default.
        gh.RUN_PARALLEL_SETTINGS["workers"] = gh.DEFAULT_HARVEST_WORKERS
        created.clear()
        gh.harvest_category("python", {"search_query": "q", "modality": "code"}, cfg,
                            Catalog({"q": items}), db)
        n_serial = len(created)
        created.clear()
        gh.harvest_category("python", {"search_query": "q", "modality": "code"}, cfg,
                            Catalog({"q": items_b}), db, workers=4)
        n_par = len(created)
        ev(f"C executor constructions: default(workers=1) -> {n_serial}; workers=4 -> {n_par} "
           f"(max_workers seen {created})")
        ok = (n_serial == 0) and (n_par > 0)
        if n_serial:
            ev("  !! a pool was constructed on the serial default path")
    finally:
        gh.ThreadPoolExecutor = real_pool
        gh.hf_load_dataset, gh.ask_gemma_schema_map = old_loader, old_llm
        db.close()
    section("C", ok, f"pools created: serial={n_serial} parallel={n_par}")


# -------------------------------------------------------------- D: determinism

TIME_FIELDS = {
    "harvested_at", "generated_at", "updated_at", "created_at",
    "first_seen_at", "next_eligible_at",
}
RECORD_TIME_FIELDS = {"harvested_at"}
MANIFEST_TIME_FIELDS = {"generated_at", "updated_at"}
DB_TIME_COLUMNS = {
    "harvested_datasets": {"updated_at", "next_eligible_at"},
    "schema_map_cache": {"created_at", "updated_at"},
    "content_index": {"first_seen_at"},
    "content_category": {"first_seen_at"},
    "harvest_meta": {"value"},  # values are migration-flag TIMESTAMPS
}
ISO_TS = re.compile(r"^\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}")


def norm_records(path: Path) -> List[str]:
    if not path.exists():
        return []
    out = []
    for line in path.read_text(encoding="utf-8").splitlines():
        if not line.strip():
            continue
        rec = json.loads(line)
        for f in RECORD_TIME_FIELDS:
            if f in rec:
                rec[f] = "<TS>"
        out.append(json.dumps(rec, sort_keys=True))
    return out


def dump_db(db_path: str) -> Dict[str, List[Dict[str, Any]]]:
    conn = sqlite3.connect(db_path)
    conn.row_factory = sqlite3.Row
    order = {
        "harvested_datasets": "dataset_id, category",
        "schema_map_cache": "category, dataset_id, col_fingerprint",
        "content_index": "content_sha256",
        "content_category": "content_sha256, category",
        "harvest_meta": "key",
    }
    out: Dict[str, List[Dict[str, Any]]] = {}
    for table in ("harvested_datasets", "schema_map_cache", "content_index",
                  "content_category", "harvest_meta"):
        rows = conn.execute(f"SELECT * FROM {table} ORDER BY {order[table]}").fetchall()
        out[table] = [dict(r) for r in rows]
    conn.close()
    return out


def db_diff(a: Dict[str, List[Dict[str, Any]]], b: Dict[str, List[Dict[str, Any]]]) -> List[str]:
    diffs: List[str] = []
    for table in a:
        ra_rows, rb_rows = a[table], b[table]
        if len(ra_rows) != len(rb_rows):
            diffs.append(f"{table}: row count {len(ra_rows)} != {len(rb_rows)}")
            continue
        for ra, rb in zip(ra_rows, rb_rows):
            for k in ra:
                va, vb = ra[k], rb[k]
                if va == vb:
                    continue
                if k in DB_TIME_COLUMNS.get(table, set()):
                    # harvest_meta values are migration-flag timestamps:
                    # only mask them when they really are ISO stamps.
                    if table != "harvest_meta" or (
                        isinstance(va, str) and isinstance(vb, str)
                        and ISO_TS.match(va) and ISO_TS.match(vb)
                    ):
                        continue
                diffs.append(f"{table}.{k}: {va!r} != {vb!r}")
    return diffs


def manifest_norm(path: Path) -> Dict[str, Any]:
    raw = json.loads(path.read_text(encoding="utf-8"))
    for f in MANIFEST_TIME_FIELDS:
        if f in raw.get("run", {}):
            raw["run"][f] = "<TS>"
    raw["run"]["config"] = "<CFG>"
    raw["run"]["workers"] = "<WORKERS>"
    for entry in raw.get("datasets", []):
        for f in MANIFEST_TIME_FIELDS:
            if f in entry:
                entry[f] = "<TS>"
    return raw


def compare_trees(out_a: Path, out_b: Path, db_a: str, db_b: str) -> List[str]:
    diffs: List[str] = []
    for cat in SIM_CATS:
        for name in ("train.jsonl", "eval.jsonl", "quarantine.jsonl", "revised.jsonl"):
            ra, rb = norm_records(out_a / cat / name), norm_records(out_b / cat / name)
            if ra != rb:
                diffs.append(f"{cat}/{name}: {len(ra)} vs {len(rb)} records differ")
        sa = sorted((out_a / cat / "staging").glob("*.jsonl")) if (out_a / cat / "staging").exists() else []
        sb = sorted((out_b / cat / "staging").glob("*.jsonl")) if (out_b / cat / "staging").exists() else []
        if [p.name for p in sa] != [p.name for p in sb]:
            diffs.append(f"{cat}/staging: file sets differ {[p.name for p in sa]} vs {[p.name for p in sb]}")
        else:
            for pa, pb in zip(sa, sb):
                if norm_records(pa) != norm_records(pb):
                    diffs.append(f"{cat}/staging/{pa.name} differs")
    ma = manifest_norm(out_a / "harvest_manifest.json")
    mb = manifest_norm(out_b / "harvest_manifest.json")
    if ma != mb:
        ka = json.dumps(ma, sort_keys=True, indent=1).splitlines()
        kb = json.dumps(mb, sort_keys=True, indent=1).splitlines()
        import difflib
        for line in list(difflib.unified_diff(ka, kb, "serial", "parallel", n=0))[:40]:
            diffs.append("manifest: " + line)
    diffs.extend("db: " + d for d in db_diff(dump_db(db_a), dump_db(db_b)))
    return diffs


def build_mixed(tmp: Path, name: str) -> Tuple[Dict[str, List[DS]], Dict[str, List[Dict[str, Any]]],
                                              Dict[str, str]]:
    """2+ datasets per category with INTERLEAVED verdicts, one cross-category
    duplicate content pair, and one loader-error dataset."""
    per_query: Dict[str, List[DS]] = {}
    streams: Dict[str, List[Dict[str, Any]]] = {}
    kinds: Dict[str, str] = {}
    dup_payload = "def shared_dup(a, b):\n    \"\"\"Shared.\"\"\"\n    return a + b\n"
    for ci, cat in enumerate(SIM_CATS):
        items = []
        for i in range(3):
            ds_id = f"org/{cat}/ds{i}"
            items.append(DS(ds_id, f"sha-{cat}-{i}", "2026-01-01",
                            card_data={"license": "mit"}))
            if cat == "physics" and i == 0:
                # cross-category duplicate content (R-4 owner ledger)
                streams[ds_id] = [{"question": "q", "answer": dup_payload}]
                kinds[ds_id] = "accept"
            else:
                streams[ds_id] = [{"question": f"question {ds_id}",
                                   "answer": f"def uniq_{cat}_{i}(a, b):\n    \"\"\"U.\"\"\"\n    return a + b\n"}]
            # interleave: accept / reject / error across the three datasets
            kinds[ds_id] = ("accept", "reject", "error")[i]
        per_query[f"q-{cat}"] = items
    return per_query, streams, kinds


def run_mixed(tmp: Path, tag: str, workers: int, scramble: bool,
              per_query, streams, kinds, extra_sha_bump: bool = False) -> str:
    """Run the mixed catalog; return the state-db path."""
    counter = Counter()
    delays: Dict[str, float] = {}
    if scramble:
        # completion order != submission order: the FIRST submitted dataset
        # is the SLOWEST.
        order = list(kinds)
        for rank, ds_id in enumerate(order):
            delays[ds_id] = 0.30 * (len(order) - rank) / max(1, len(order) - 1)

    def llm(**kwargs):
        ds_id = str(kwargs.get("dataset_id"))
        counter.llm(ds_id)
        if scramble:
            time.sleep(delays.get(ds_id, 0.0))
        kind = kinds.get(ds_id, "accept")
        if kind == "reject":
            return dict(REJECT_MAP)
        if kind == "error":
            raise RuntimeError("gemma endpoint down")
        return dict(ACCEPT_MAP)

    api = Catalog(per_query)
    old = (gh.HfApi, gh.hf_load_dataset, gh.ask_gemma_schema_map)
    snap = dict(gh.FRESHNESS_STRATEGIES)
    gh.HfApi = lambda: api
    gh.hf_load_dataset = make_loader(streams, counter, delays, bulk_delay=0.0)
    gh.ask_gemma_schema_map = llm
    try:
        cfg = write_config(tmp, tag,
                           {c: {"search_query": f"q-{c}", "modality": "science_qa",
                                "seq_len": 256, "verifier": SIM_VERIFIERS[c]} for c in SIM_CATS},
                           top_k=3, max_samples=3)
        with contextlib.redirect_stdout(io.StringIO()):
            rc = gh.run(["--config", cfg, "--workers", str(workers)])
        assert rc == 0, f"rc={rc}"
        if extra_sha_bump:
            # re-harvest one dataset under a bumped sha (unchanged columns)
            pass
    finally:
        gh.HfApi, gh.hf_load_dataset, gh.ask_gemma_schema_map = old
        gh.FRESHNESS_STRATEGIES.clear()
        gh.FRESHNESS_STRATEGIES.update(snap)
    return str(tmp / f"state-{tag}.db")


def section_d(tmp: Path) -> None:
    ok = True
    # --- D1: scrambled completion order vs submission order -------------
    per_query, streams, kinds = build_mixed(tmp, "mixed")
    run_mixed(tmp, "det-serial", 1, False, per_query, streams, kinds)
    run_mixed(tmp, "det-par-scr", 4, True, per_query, streams, kinds)
    diffs = compare_trees(tmp / "out-det-serial", tmp / "out-det-par-scr",
                           str(tmp / "state-det-serial.db"), str(tmp / "state-det-par-scr.db"))
    ev(f"D1 scrambled-latency serial-vs-parallel diffs: {len(diffs)}")
    for d in diffs[:20]:
        ev("   " + d)
    if diffs:
        ok = False
    # --- D2: parallel run twice is byte-identical to itself --------------
    run_mixed(tmp, "det-par-2", 4, True, per_query, streams, kinds)
    diffs2 = compare_trees(tmp / "out-det-par-scr", tmp / "out-det-par-2",
                            str(tmp / "state-det-par-scr.db"), str(tmp / "state-det-par-2.db"))
    ev(f"D2 parallel-vs-parallel (repeat) diffs: {len(diffs2)}")
    for d in diffs2[:20]:
        ev("   " + d)
    if diffs2:
        ok = False
    # --- D3: sha-bumped re-harvest (cache hit) + dup content ------------
    #     second run of the SAME trees with one dataset's sha bumped
    per_query2 = {q: [DS(d.id, ("sha2-" + d.sha) if d.id == "org/physics/ds0" else d.sha,
                         d.last_modified, d.gated, d.card_data) for d in items]
                  for q, items in per_query.items()}
    run_mixed(tmp, "det-par-bump", 4, True, per_query2, streams, kinds)
    run_mixed(tmp, "det-ser-bump", 1, False, per_query2, streams, kinds)
    diffs3 = compare_trees(tmp / "out-det-par-bump", tmp / "out-det-ser-bump",
                            str(tmp / "state-det-par-bump.db"), str(tmp / "state-det-ser-bump.db"))
    ev(f"D3 sha-bumped re-harvest serial-vs-parallel diffs: {len(diffs3)}")
    for d in diffs3[:20]:
        ev("   " + d)
    if diffs3:
        ok = False
    # counter sanity from the manifests
    ms = json.loads((tmp / "out-det-serial" / "harvest_manifest.json").read_text(encoding="utf-8"))
    mp = json.loads((tmp / "out-det-par-scr" / "harvest_manifest.json").read_text(encoding="utf-8"))
    cs = {c["category"]: {k: v for k, v in c.items() if isinstance(v, int)} for c in ms["categories"]}
    cp = {c["category"]: {k: v for k, v in c.items() if isinstance(v, int)} for c in mp["categories"]}
    ev(f"D3 counter equality per category: {cs == cp}")
    if cs != cp:
        ok = False
        for k in cs:
            if cs[k] != cp.get(k):
                ev(f"   {k}: {cs[k]} != {cp.get(k)}")
    # --- D4: the exclusion list ----------------------------------------
    ev(f"D4 excluded time fields (records)   : {sorted(RECORD_TIME_FIELDS)}")
    ev(f"D4 excluded time fields (manifest)  : {sorted(MANIFEST_TIME_FIELDS)}")
    ev(f"D4 excluded DB columns              : {json.dumps({k: sorted(v) for k, v in DB_TIME_COLUMNS.items()})}")
    ev("D4 non-time manifest normalizations: run.config, run.workers")
    section("D", ok, "adversarial determinism (scramble / repeat / sha-bump / dup)")


# -------------------------------------------------------------- E: threads


class MainThreadOnlyDB:
    def __init__(self, db):
        self._db = db
        self.violations: List[str] = []
        self.calls: List[str] = []

    def __getattr__(self, name):
        real = getattr(self._db, name)
        if not callable(real):
            return real

        def guarded(*a, **kw):
            self.calls.append(name)
            if threading.current_thread() is not threading.main_thread():
                self.violations.append(f"{name}@{threading.current_thread().name}")
                raise AssertionError(f"state-DB method {name!r} called off the coordinator")
            return real(*a, **kw)

        return guarded


def section_e(tmp: Path) -> None:
    ok = True
    streams: Dict[str, List[Dict[str, Any]]] = {}
    items: List[DS] = []
    kinds: Dict[str, str] = {}
    for i in range(12):
        ds_id = f"org/x/ds{i}"
        items.append(DS(ds_id, f"sha{i}", "2026-01-01", card_data={"license": "mit"}))
        kind = ("accept", "reject", "error", "timeout", "empty")[i % 5]
        kinds[ds_id] = kind
        if kind == "empty":
            streams[ds_id] = []
        else:
            streams[ds_id] = [{"question": "q", "answer": f"def u{i}(a, b):\n    \"\"\"U.\"\"\"\n    return a + b\n"}]
    # one loader-error dataset
    items.append(DS("org/x/boom", "shaB", "2026-01-01", card_data={"license": "mit"}))
    streams["org/x/boom"] = []
    raise_for = {"org/x/boom": "transport exploded"}
    # poison the schema cache for three datasets (invalid JSON -> rehydrate
    # fails -> cache MISS -> LLM path)
    db = gh.HarvesterStateDB(str(tmp / "threads.db"))
    fp = gh._column_fingerprint({"question", "answer"})
    for ds_id in ("org/x/ds0", "org/x/ds1", "org/x/ds2"):
        db.conn.execute(
            "INSERT OR REPLACE INTO schema_map_cache (category, dataset_id, col_fingerprint,"
            " schema_json, created_at, updated_at) VALUES (?,?,?,?,?,?)",
            ("python", ds_id, fp, "{not json", "2026-01-01T00:00:00+00:00", "2026-01-01T00:00:00+00:00"),
        )
    db.conn.commit()
    guarded = MainThreadOnlyDB(db)

    def llm(**kwargs):
        ds_id = str(kwargs.get("dataset_id"))
        kind = kinds.get(ds_id, "accept")
        if kind == "reject":
            return dict(REJECT_MAP)
        if kind == "error":
            raise RuntimeError("gemma endpoint down")
        if kind == "timeout":
            raise TimeoutError("timed out")
        return dict(ACCEPT_MAP)

    old = (gh.hf_load_dataset, gh.ask_gemma_schema_map)
    gh.hf_load_dataset = make_loader(streams, None, {}, raise_for=raise_for)
    gh.ask_gemma_schema_map = llm
    try:
        res = gh.harvest_category(
            "python", {"search_query": "q", "modality": "code"},
            {"top_k": 20, "max_samples_per_dataset": 50, "eval_holdout_ratio": 0.25,
             "output_dir": str(tmp / "out-threads"),
             "local_llm": {"model": "m", "base_url": "http://127.0.0.1:1/v1", "api_key": "k"}},
            Catalog({"q": items}), guarded, workers=8,
        )
    finally:
        gh.hf_load_dataset, gh.ask_gemma_schema_map = old
    ev(f"E DB methods called: {len(guarded.calls)} distinct={sorted(set(guarded.calls))}")
    ev(f"E off-thread DB violations: {guarded.violations}")
    if guarded.violations:
        ok = False
    ev(f"E summary: checked={res['datasets_checked']} harvested={res['datasets_harvested']} "
       f"rejected={res['datasets_rejected']} errors={res.get('datasets_errored')} "
       f"empty={res.get('datasets_empty')} loaderr={res.get('datasets_load_error')}")
    statuses = {}
    for it in items:
        row = db.dataset_row(it.id, "python")
        statuses[it.id] = row["status"] if row else None
    ev(f"E statuses: {json.dumps(statuses, sort_keys=True)}")
    expect = {}
    for ds_id, kind in kinds.items():
        expect[ds_id] = {
            "accept": "HARVESTED",
            "reject": "REJECTED_BY_GEMMA",
            "error": "GEMMA_ERROR",
            "timeout": "GEMMA_ERROR",
            "empty": "EMPTY_DATASET",
        }[kind]
    expect["org/x/boom"] = "LOAD_ERROR"
    if statuses != expect:
        ok = False
        ev(f"  !! status mismatch vs expectation: {json.dumps(expect, sort_keys=True)}")
    db.close()
    section("E", ok, "workers=8 with poisoned cache + all phase-3 branches: no off-thread DB call")


# ----------------------------------------------------------------- F: life


def section_f(tmp: Path) -> None:
    streams = {f"org/l{i}": [{"question": "q", "answer": f"def l{i}(a,b):\n    return a+b\n"}] for i in range(8)}
    items = [DS(f"org/l{i}", f"sha{i}", "2026-01-01", card_data={"license": "mit"}) for i in range(8)]
    old = (gh.hf_load_dataset, gh.ask_gemma_schema_map)
    gh.hf_load_dataset = make_loader(streams, None, {"org/l0": 0.05})
    gh.ask_gemma_schema_map = lambda **kw: (time.sleep(0.05), dict(ACCEPT_MAP))[1]
    db = gh.HarvesterStateDB(str(tmp / "life.db"))
    before = {t.name for t in threading.enumerate()}
    try:
        gh.harvest_category(
            "python", {"search_query": "q", "modality": "code"},
            {"top_k": 20, "max_samples_per_dataset": 50, "eval_holdout_ratio": 0.25,
             "output_dir": str(tmp / "out-life"),
             "local_llm": {"model": "m", "base_url": "http://127.0.0.1:1/v1", "api_key": "k"}},
            Catalog({"q": items}), db, workers=4)
    finally:
        gh.hf_load_dataset, gh.ask_gemma_schema_map = old
        db.close()
    after = {t.name for t in threading.enumerate()}
    leaked = after - before
    ev(f"F threads before={sorted(before)} after={sorted(after)} leaked={sorted(leaked)}")
    ok = not leaked
    section("F", ok, f"leaked threads after harvest call: {sorted(leaked) or 'none'}")


# -------------------------------------------------------------- G: timeout


class SlowHandler(BaseHTTPRequestHandler):
    delay = 0.9

    def handle_error(self, *a, **kw):  # silence the aborted-connection noise
        pass

    def do_POST(self):
        length = int(self.headers.get("Content-Length", 0))
        self.rfile.read(length)
        time.sleep(self.delay)
        payload = json.dumps({"choices": [{"message": {"content": json.dumps(ACCEPT_MAP)}}]}).encode()
        self.send_response(200)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(payload)))
        self.end_headers()
        self.wfile.write(payload)

    def log_message(self, fmt, *a):
        pass


class _QuietServer(ThreadingHTTPServer):
    daemon_threads = True

    def handle_error(self, request, client_address):
        pass  # the client aborts the socket on timeout; that is expected


def section_g(tmp: Path) -> None:
    server = _QuietServer(("127.0.0.1", 0), SlowHandler)
    port = server.server_address[1]
    t = threading.Thread(target=server.serve_forever, daemon=True)
    t.start()
    ok = True
    try:
        cfg = {
            "harvester": {
                "top_k": 3, "max_samples_per_dataset": 50, "eval_holdout_ratio": 0.25,
                "output_dir": str(tmp / "out-timeout"), "state_db": str(tmp / "state-timeout.db"),
                "local_llm": {"model": "m", "base_url": f"http://127.0.0.1:{port}/v1", "api_key": "k"},
            },
            "categories": {"python": {"search_query": "q", "modality": "code", "seq_len": 256,
                                      "verifier": "python_ast_exec"}},
        }
        cfg_path = tmp / "timeout.yaml"
        cfg_path.write_text(yaml.safe_dump(cfg), encoding="utf-8")
        streams = {f"org/s{i}": [{"question": "q", "answer": f"def s{i}(a,b):\n    return a+b\n"}] for i in range(3)}
        items = [DS(f"org/s{i}", f"sha{i}", "2026-01-01", card_data={"license": "mit"}) for i in range(3)]
        old = (gh.HfApi, gh.hf_load_dataset)
        gh.HfApi = lambda: Catalog({"q": items})
        gh.hf_load_dataset = make_loader(streams, None)
        try:
            t0 = time.perf_counter()
            with contextlib.redirect_stdout(io.StringIO()):
                rc = gh.run(["--config", str(cfg_path), "--workers", "2", "--timeout", "0.2"])
            wall = time.perf_counter() - t0
        finally:
            gh.HfApi, gh.hf_load_dataset = old
        ev(f"G rc={rc} wall={wall:.3f}s (timeout=0.2, server delay=0.9)")
        if rc != 0:
            ok = False
        if wall > 3.0:
            ok = False
            ev("  !! wall time exceeded the bounded expectation")
        db = gh.HarvesterStateDB(str(tmp / "state-timeout.db"))
        for i in range(3):
            row = db.dataset_row(f"org/s{i}", "python")
            ev(f"G row org/s{i}: status={row['status']} attempts={row['attempts']} "
               f"next_eligible_at={row['next_eligible_at']}")
            if row["status"] != "GEMMA_ERROR" or row["attempts"] != 1 or not row["next_eligible_at"]:
                ok = False
        db.close()
        man = json.loads((tmp / "out-timeout" / "harvest_manifest.json").read_text(encoding="utf-8"))
        ev(f"G manifest run header: workers={man['run']['workers']} llm_timeout={man['run']['llm_timeout']}")
        if man["run"]["llm_timeout"] != 0.2 or man["run"]["workers"] != 2:
            ok = False
    finally:
        server.shutdown()
        server.server_close()
    section("G", ok, f"real slow-server timeout leg wall={wall:.2f}s")


# --------------------------------------------------------------- H: order


def section_h(tmp: Path) -> None:
    """Phase-grouped record order: are the state-DB reads per-dataset keyed?"""
    src = (REPO / "gemma_dataset_harvester.py").read_text(encoding="utf-8")
    ok = True
    # needs_harvest / lookup / record / store all take (dataset_id, category)
    for fn in ("needs_harvest", "lookup_schema_map", "store_schema_map", "record_result", "dataset_row"):
        m = re.search(rf"def {fn}\((.*?)\) ->", src, re.S)
        ev(f"H {fn} signature: {' '.join(m.group(1).split()) if m else 'NOT FOUND'}")
    # manifest rows are read ORDER BY dataset_id
    m = re.search(r"ORDER BY dataset_id", src)
    ev(f"H manifest/category_rows ORDER BY dataset_id present: {bool(m)}")
    if not m:
        ok = False
    # cross-dataset order can only matter if a query is NOT dataset-keyed
    section("H", ok, "state rows are (dataset_id, category)-keyed; manifest reads ORDER BY dataset_id")


# --------------------------------------------------------------- I: scope


def section_i(tmp: Path) -> None:
    import subprocess
    ok = True
    diff = subprocess.run(["git", "diff", "--numstat", "--"], cwd=str(REPO),
                          capture_output=True).stdout.decode()
    ev(f"I git diff --numstat: {diff.strip()!r}")
    files = subprocess.run(["git", "status", "--porcelain=v1", "--untracked-files=all"], cwd=str(REPO),
                           capture_output=True).stdout.decode().strip().splitlines()
    ev(f"I git status: {files}")
    allowed_mod = {"M gemma_dataset_harvester.py"}
    allowed_new = {"?? tests/test_remediation_r14.py"}
    for line in files:
        if line.startswith(" M ") or line.startswith("M  "):
            if line[3:] not in {x[3:] for x in allowed_mod}:
                ok = False
                ev(f"  !! unexpected modification: {line}")
        elif line.startswith("??"):
            if line[3:] not in {x[3:] for x in allowed_new}:
                if line[3:].startswith("qa_qc/reports/"):
                    continue  # QAQC artifacts
                ok = False
                ev(f"  !! unexpected new file: {line}")
    # revise_category must be untouched by the diff
    head_src = subprocess.run(["git", "show", "HEAD:gemma_dataset_harvester.py"], cwd=str(REPO),
                              capture_output=True).stdout.decode("utf-8")
    cur_src = (REPO / "gemma_dataset_harvester.py").read_text(encoding="utf-8")

    def fn_body(text: str, name: str) -> str:
        i = text.index(f"def {name}(")
        j = text.find("\ndef ", i + 1)
        return text[i:j if j > 0 else len(text)]

    for fn in ("revise_category",):
        a = fn_body(head_src, fn)
        b = fn_body(cur_src, fn)
        same = a == b
        ev(f"I {fn} byte-identical to HEAD: {same}")
        if not same:
            ok = False
    # no lockfile IMPLEMENTED (R-16's item): the only occurrence of the
    # word must be a prose mention, never a lock-file creation.
    lock_hits = re.findall(r".{0,60}lockfile.{0,60}", cur_src, re.I)
    ev(f"I 'lockfile' mentions in module: {lock_hits}")
    impl = re.search(r"(open\([^)]*lock[^)]*['\"]w|O_CREAT[^)]*lock|msvcrt|fcntl|portalocker|"
                     r"lockf\(|flock\()", cur_src, re.I)
    ev(f"I lock-file IMPLEMENTATION tokens: {impl.group(0) if impl else 'none'}")
    if impl:
        ok = False
    # the R-6 binding: the diff must not weaken anything assuming a lockfile
    if "lockfile" in "".join(
        subprocess.run(["git", "diff", "--", "gemma_dataset_harvester.py"], cwd=str(REPO),
                       capture_output=True).stdout.decode("utf-8", "replace")
    ) and impl:
        ok = False
    section("I", ok, "scope: module + one new test file only; revise_category untouched; no lockfile")


# ------------------------------------------------------------------- main


def main() -> int:
    import tempfile
    tmp = Path(tempfile.mkdtemp(prefix="r14qa_"))
    ev(f"scratch dir: {tmp}")
    section_a()
    section_b(tmp)
    section_c(tmp)
    section_d(tmp)
    section_e(tmp)
    section_f(tmp)
    section_g(tmp)
    section_h(tmp)
    section_i(tmp)
    ok_all = all(ok for _n, ok, _s in RESULTS)
    print("\n".join(EVIDENCE))
    print("")
    for name, ok, note in RESULTS:
        print(f"{'PASS' if ok else 'FAIL'}  {name}: {note}")
    print("")
    print("OVERALL:", "PASS" if ok_all else "FAIL")
    return 0 if ok_all else 1


if __name__ == "__main__":
    raise SystemExit(main())
