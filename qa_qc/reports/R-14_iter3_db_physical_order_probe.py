"""R-14 iteration-3 — auditor RC3 experiment (RUN FIRST, then pick (a)/(b)).

Question: do the serial (workers=1) and parallel (workers=4) legs of the
FULL 7-category simulation (the exact catalog/streams/config of
test_serial_vs_parallel_outputs_byte_identical) agree in the state DB in
PHYSICAL row order — `SELECT rowid, *` per table, no ORDER BY, times
stripped by the same strip_times normalization?

The repo's determinism test currently compares the DB order-INSENSITIVELY
(`sorted(repr(row) ...)`).  Option (a) of the auditor's RC3 would make the
comparison physical-order ("INCLUDING ORDERING" then becomes literally
true); option (b) would instead scope the prose to a multiset comparison.
This probe prints the empirical answer per table.
"""
import importlib.util
import re
import sqlite3
import sys
import tempfile
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO))

# Reuse the r14 test module's own sim helpers so the catalog/config are the
# determinism test's EXACT scenario.
_spec = importlib.util.spec_from_file_location(
    "r14mod", REPO / "tests" / "test_remediation_r14.py"
)
r14 = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(r14)

import gemma_dataset_harvester as gh  # noqa: E402

TABLES = ("harvested_datasets", "schema_map_cache", "content_index",
          "content_category", "harvest_meta")


def strip_times(text: str) -> str:
    return re.sub(r"'\d{4}-\d{2}-\d{2}T[^']*'", "'<TS>'", text)


def run_leg(tag: str, workers: int) -> Path:
    tmp = Path(tempfile.mkdtemp(prefix=f"r14phys_{tag}_"))
    per_query, streams = r14._sim_catalog_and_streams()
    gh.HfApi = lambda: r14._Catalog(per_query)
    gh.hf_load_dataset = r14._sim_loader(streams, None)
    gh.ask_gemma_schema_map = r14._sim_llm(None)
    cfg_path = r14._sim_config(tmp, tag)
    rc = gh.run(["--config", cfg_path, "--workers", str(workers)])
    assert rc == 0, f"run({tag}) rc={rc}"
    return tmp / f"state-sim-{tag}.yaml.db"


def dump(db_path: Path) -> dict:
    conn = sqlite3.connect(str(db_path))
    out = {}
    for table in TABLES:
        rows = conn.execute(f"SELECT rowid, * FROM {table}").fetchall()
        out[table] = [strip_times(repr(r)) for r in rows]
    conn.close()
    return out


def compare(serial: dict, par: dict, label: str) -> bool:
    print(f"== {label}: physical (rowid) order comparison per table ==")
    all_physical = True
    all_multiset = True
    for table in TABLES:
        phys_eq = serial[table] == par[table]
        multi_eq = sorted(serial[table]) == sorted(par[table])
        all_physical = all_physical and phys_eq
        all_multiset = all_multiset and multi_eq
        print(f"{table:22s} rows={len(serial[table]):4d}  physical_equal={phys_eq}"
              f"  multiset_equal={multi_eq}")
        if not phys_eq:
            for i, (a, b) in enumerate(zip(serial[table], par[table])):
                if a != b:
                    print(f"    first divergence at rowid position {i}:")
                    print(f"      serial: {a[:160]}")
                    print(f"      par   : {b[:160]}")
                    break
            if len(serial[table]) != len(par[table]):
                print(f"    row COUNTS differ: {len(serial[table])} vs {len(par[table])}")
    print()
    print(f"[{label}] PHYSICAL ORDER: serial == parallel across ALL tables -> {all_physical}")
    print(f"[{label}] MULTISET      : serial == parallel across ALL tables -> {all_multiset}")
    print()
    return all_physical


# ---------------------------------------------------------------- scenario A
# The determinism test's EXACT current scenario (all-success catalog).
serial = dump(run_leg("serial", 1))
par = dump(run_leg("par", 4))
a_ok = compare(serial, par, "scenario A: all-success 7-category sim (current test scenario)")
print("[scenario A] harvested_datasets physical (rowid) order, serial leg:")
for row in serial["harvested_datasets"]:
    print("   ", row[:150])


# ---------------------------------------------------------------- scenario B
# MIXED outcomes — the scenario class the auditor's caveat names ("the
# rowid sequence could legitimately differ if record order differs across
# phases"): the disclosed phase-grouped record_result order (LICENSE_
# BLOCKED in the candidate loop, LOAD_ERROR/EMPTY_DATASET at phase-1
# intake, GEMMA_ERROR at phase-3 intake, REJECTED/HARVESTED in the
# phase-4 row loops) makes the physical row order DIVERGE from candidate
# order; do the two legs still agree on it?
def run_mixed_leg(tag: str, workers: int) -> Path:
    tmp = Path(tempfile.mkdtemp(prefix=f"r14mix_{tag}_"))
    per_query, streams = {}, {}
    llm_by_ds = {}

    def llm(**kwargs):
        ds = kwargs.get("dataset_id")
        kind = llm_by_ds.get(ds)
        if kind == "reject":
            return {"accept": False, "reason": "no", "header_col": None,
                    "target_col": None, "test_col": None, "is_raw_code_file": False}
        if kind == "boom":
            raise RuntimeError("gemma down")
        return dict(r14.QA_MAP)

    # 8 candidates per category — the SHIPPED determinism test's exact
    # _MIX_KINDS (tests/test_remediation_r14.py): _sim_config's top_k=4
    # means each rank source sees at most top_k*2=8 items and
    # dedup+per-source caps admit exactly these 8 (downloads m0-m3,
    # likes m4-m7).
    kinds = ["ok", "blocked", "ok", "empty", "loaderr", "boom", "reject", "ok"]
    for cat in r14._SIM_CATEGORIES:
        items = []
        for i, kind in enumerate(kinds):
            ds_id = f"org/{cat}/m{i}"
            if kind == "blocked":
                card = {"license": "cc-by-nc-4.0"}
            else:
                card = {"license": "mit"}
            items.append(r14._DS(ds_id, f"msha-{cat}-{i}", "2026-01-01", card_data=card))
            if kind in ("ok", "boom", "reject"):
                # boom/reject MUST have a healthy preview stream so they
                # reach the LLM phase (GEMMA_ERROR phase-3 / REJECTED
                # phase-4 recordings); only "loaderr" omits the key.
                answer = (f"def f_{cat.replace('_', '')}_{i}(a, b):\n"
                          "    \"\"\"Add.\"\"\"\n    return a + b\n") \
                    if cat in ("power_systems", "python", "java") \
                    else f"answer text {ds_id}"
                streams[ds_id] = [{"question": f"question {ds_id}", "answer": answer}]
            elif kind == "empty":
                streams[ds_id] = []
            if kind in ("boom", "reject"):
                llm_by_ds[ds_id] = kind
        per_query[f"q-{cat}"] = items

    gh.HfApi = lambda: r14._Catalog(per_query)
    gh.hf_load_dataset = r14._sim_loader(streams, None)
    gh.ask_gemma_schema_map = llm
    cfg_path = r14._sim_config(tmp, tag)
    rc = gh.run(["--config", cfg_path, "--workers", str(workers)])
    assert rc == 0, f"run({tag}) rc={rc}"
    return tmp / f"state-sim-{tag}.yaml.db"


print()
print("== scenario B: serial harvested_datasets physical order (rowid) ==")
b_serial = dump(run_mixed_leg("mxserial", 1))
for row in b_serial["harvested_datasets"][:20]:
    print("   ", row[:130])
print(f"    ... {len(b_serial['harvested_datasets'])} rows total")
b_par = dump(run_mixed_leg("mxpar", 4))
b_ok = compare(b_serial, b_par, "scenario B: mixed-outcome 7-category sim")

print()
print("VERDICT: option (a) is " + ("POSSIBLE (physical order agrees in BOTH scenarios)"
      if a_ok and b_ok else "IMPOSSIBLE without behavior change (physical order diverges)"))
