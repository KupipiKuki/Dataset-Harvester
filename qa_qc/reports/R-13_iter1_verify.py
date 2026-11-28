"""
QAQC adversarial verification harness for remediation R-13 (iteration 1).

Read-only with respect to repo source/tests/probes. Writes nothing but
scratch state under a temp dir.

Sections (see the task prompt's FIRSTHAND ADVERSARIAL MATRIX):
  (i)   poison resistance (direct cache-row tampering, incl. parse spy)
  (ii)  category scoping of the cache key
  (iii) stream shape on a cache hit (own event-armed loader)
  (iv)  license gate ordering (no cache consult / no cache write)
  (v)   nothing cached on failure paths (SCHEMA_INVALID / GEMMA_ERROR)
  (vi)  migration v4 -> v5 (pre-fix module in the scratch worktree)
  (vii) fingerprint semantics (order, unicode, superset/subset, empty)
  (viii) counters / manifest shape
  (ix)  taxonomy frozen + cache-vs-LLM record byte-identity
  (x)   parse_schema_map required-parameter widening
  (xi)  scope
  (A)   ACCEPTANCE JUDGEMENT: identical-second-run vs version-bump-second-run
"""
from __future__ import annotations

import ast
import inspect
import json
import re
import subprocess
import sys
import tempfile
import traceback
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Dict, List

REPO = Path(r"O:\Data\Programming\Github\Dataset Harvester")
SCRATCH = Path(r"C:\Users\jmc53\AppData\Local\Temp\opencode\R13_scratch")
sys.path.insert(0, str(REPO))

import gemma_dataset_harvester as gh  # noqa: E402

RESULTS: List[Dict[str, Any]] = []
TMP = Path(tempfile.mkdtemp(prefix="r13qaqc_"))

# Pristine references captured at import time: the harness replaces module
# globals with doubles, so the "REAL path" checks must restore them.
REAL_ASK = gh.ask_gemma_schema_map
REAL_CHAT = gh._gemma_chat_completion


def check(section: str, name: str, ok: bool, detail: str = "") -> bool:
    RESULTS.append({"section": section, "name": name, "ok": bool(ok), "detail": detail})
    print(f"[{'OK ' if ok else 'FAIL'}] {section} :: {name}" + (f" -- {detail}" if detail else ""))
    return bool(ok)


# ----------------------------------------------------------------- doubles
@dataclass
class _DS:
    id: str
    sha: str
    last_modified: str
    gated: bool = False
    card_data: Any = None


class _EnrichedAPI:
    def __init__(self, items):
        self.items = items

    def list_datasets(self, search=None, sort=None, limit=None, expand=None):
        return list(self.items)


@dataclass
class _Card:
    license: Any = None


CODE_A = "def add(a, b):\n    \"\"\"Add two numbers.\"\"\"\n    total = a + b\n    return total\n"

ACCEPT_MAP = {
    "accept": True,
    "reason": "raw python source",
    "header_col": None,
    "target_col": "content",
    "test_col": None,
    "is_raw_code_file": True,
}
REJECT_MAP = {
    "accept": False,
    "reason": "irrelevant for the target category",
    "header_col": None,
    "target_col": None,
    "test_col": None,
    "is_raw_code_file": False,
}


def _cfg(tag: str, max_samples: int = 50, **over) -> Dict[str, Any]:
    cfg = {
        "top_k": 5,
        "max_samples_per_dataset": max_samples,
        "eval_holdout_ratio": 0.25,
        "output_dir": str(TMP / f"out-{tag}"),
        "local_llm": {"model": "gemma3:12b", "base_url": "http://127.0.0.1:1/v1", "api_key": "local"},
    }
    cfg.update(over)
    return cfg


def _db(tag: str) -> gh.HarvesterStateDB:
    return gh.HarvesterStateDB(str(TMP / f"state-{tag}.db"))


def _rows(db, category: str = "python"):
    return db.conn.execute(
        "SELECT category, dataset_id, col_fingerprint, schema_json FROM schema_map_cache WHERE category=?",
        (category,),
    ).fetchall()


def _payload(db, ds_id, category="python"):
    return json.loads(db.dataset_row(ds_id, category)["schema_json"])


def _harvest(tag, db, items, rows, llm_map=None, llm_exc=None, max_samples=50,
             category="python", cat_cfg=None):
    """One harvest_category call with a canned LLM. Returns (res, llm_calls).

    llm_calls counts the LLM calls made BY THIS CALL (0 on a cache hit).
    """
    calls = {"llm": 0}

    def loader(ds_id, split="train", streaming=True):
        return iter([dict(r) for r in rows])

    def llm(**kwargs):
        calls["llm"] += 1
        if llm_exc is not None:
            raise llm_exc
        return dict(llm_map or ACCEPT_MAP)

    gh.ask_gemma_schema_map = llm
    res = gh.harvest_category(
        category, cat_cfg or {"search_query": "q", "modality": "code"},
        _cfg(tag, max_samples=max_samples), _EnrichedAPI(items), db,
        dataset_loader=loader,
    )
    return res, calls["llm"]


# ------------------------------------------------------------ (i) poison
# poisons whose rehydrated canonical form is EXPECTED to be a HIT:
#   * accept_false_string -> coercible boolean (documented R-1 leniency)
#   * extra_keys / nested_object_value / huge_schema_json -> parse_schema_map
#     IGNORES unknown keys and coerces `reason` to str, so the canonical
#     rehydrated map is the LLM-equivalent canonical map (a HIT).
COERCIBLE_HITS = {"accept_false_string", "extra_keys", "nested_object_value", "huge_schema_json"}
POISONS = {
    "ghost_column": json.dumps(dict(ACCEPT_MAP, target_col="ghost_col")),
    "bool_yes": json.dumps(dict(ACCEPT_MAP, is_raw_code_file="yes")),
    "bool_maybe": json.dumps(dict(ACCEPT_MAP, accept="maybe")),
    "broken_json": "{this is not json",
    "missing_accept": json.dumps({"reason": "no accept key", "target_col": "content"}),
    "missing_target_when_accept": json.dumps({"accept": True, "reason": "no target"}),
    "extra_keys": json.dumps(dict(ACCEPT_MAP, junk_field="x", another=[1, 2, 3])),
    "nested_object_value": json.dumps(dict(ACCEPT_MAP, reason={"a": {"b": [1, {"c": 2}]}})),
    "list_value_target": json.dumps(dict(ACCEPT_MAP, target_col=["content"])),
    "int_accept": json.dumps(dict(ACCEPT_MAP, accept=1)),
    "float_accept": json.dumps(dict(ACCEPT_MAP, accept=0.5)),
    "null_string_target": json.dumps(dict(ACCEPT_MAP, target_col="null")),
    "huge_schema_json": json.dumps(dict(ACCEPT_MAP, reason="x" * 200000)),
    "accept_false_string": json.dumps(dict(ACCEPT_MAP, accept="false")),
    "header_ghost": json.dumps(dict(ACCEPT_MAP, header_col="ghost_col")),
}
CANONICAL_KEYS = {"accept", "reason", "header_col", "target_col", "test_col", "is_raw_code_file"}


def sec_i_poison() -> None:
    """(i) POISON RESISTANCE - direct cache-row tampering, parse spy."""
    spy_calls: List[Any] = []
    real_parse = gh.parse_schema_map

    def spy(raw, preview_columns):
        spy_calls.append((raw, preview_columns))
        return real_parse(raw, preview_columns)

    gh.parse_schema_map = spy
    try:
        for name, poisoned_text in POISONS.items():
            db = _db(f"poison-{name}")
            items = [_DS("org/ds", "sha1", "2026-01-01")]
            rows = [{"content": CODE_A}]
            res1, llm1 = _harvest(f"poison-{name}", db, items, rows)
            assert res1["schema_cache_misses"] == 1 and llm1 == 1, (res1, llm1)

            db.conn.execute(
                "UPDATE schema_map_cache SET schema_json=? WHERE dataset_id='org/ds'",
                (poisoned_text,),
            )
            db.conn.commit()
            assert _rows(db)[0][3] == poisoned_text

            spy_calls.clear()
            items[0] = _DS("org/ds", "sha2", "2026-02-01")
            res, llm2 = _harvest(f"poison-{name}", db, items, rows)

            saw_cached = any(isinstance(r, str) and r == poisoned_text for r, _ in spy_calls)
            check("(i)", f"poison[{name}]: choke point called on the CACHED text",
                  saw_cached, f"spy_calls={len(spy_calls)}")
            check("(i)", f"poison[{name}]: LIVE preview keys passed to the choke point",
                  any(cols is not None and set(cols) == {"content"} for _, cols in spy_calls),
                  f"cols={[list(c) if c is not None else None for _, c in spy_calls]}")
            check("(i)", f"poison[{name}]: hits+misses == 1 verdict attempted",
                  res["schema_cache_hits"] + res["schema_cache_misses"] == 1,
                  f"hits={res['schema_cache_hits']} misses={res['schema_cache_misses']}")

            is_hit = name in COERCIBLE_HITS
            check("(i)", f"poison[{name}]: {'HIT' if is_hit else 'MISS'} classification",
                  (res["schema_cache_hits"] == 1) if is_hit else (res["schema_cache_misses"] == 1),
                  f"hits={res['schema_cache_hits']} misses={res['schema_cache_misses']}")

            payload = _payload(db, "org/ds")
            status = db.dataset_row("org/ds", "python")["status"]
            if is_hit:
                # the rehydrated canonical map (6 canonical keys, literal
                # types) is what reaches the pipeline
                canon = {k: payload.get(k) for k in CANONICAL_KEYS}
                if name == "accept_false_string":
                    check("(i)", f"poison[{name}]: coercible 'false' -> literal False + "
                                 f"REJECTED_BY_GEMMA, 0 LLM calls",
                          status == "REJECTED_BY_GEMMA" and payload["accept"] is False
                          and llm2 == 0 and res["datasets_rejected"] == 1,
                          f"status={status} accept={payload['accept']!r} llm={llm2}")
                else:
                    check("(i)", f"poison[{name}]: HIT -> the CANONICAL rehydrated map reaches "
                                 f"the pipeline (6 canonical keys, literal types)",
                          status == "HARVESTED" and payload["accept"] is True
                          and llm2 == 0
                          and canon["accept"] is True and canon["target_col"] == "content"
                          and isinstance(canon["reason"], str)
                          and not (CANONICAL_KEYS - set(canon)),
                          f"status={status} canon={canon} llm={llm2}")
                check("(i)", f"poison[{name}]: FLAG - a HIT does not rewrite the non-canonical row in place",
                      json.loads(_rows(db)[0][3]) != ACCEPT_MAP,
                      f"stored={_rows(db)[0][3][:70]!r}")
            else:
                check("(i)", f"poison[{name}]: the poison never reached the pipeline "
                             f"(LLM verdict stands, 1 new LLM call)",
                      status == "HARVESTED" and payload["accept"] is True and llm2 == 1,
                      f"status={status} accept={payload['accept']!r} llm={llm2}")
                check("(i)", f"poison[{name}]: cache row healed by overwrite with the validated map",
                      json.loads(_rows(db)[0][3]) == ACCEPT_MAP,
                      f"healed={_rows(db)[0][3][:80]!r}")
            db.close()
    finally:
        gh.parse_schema_map = real_parse


def sec_i_flip() -> None:
    """(i-bis) coercible 'true' accept in a tampered row flips REJECT -> ACCEPT."""
    db = _db("flip")
    items = [_DS("org/ds", "sha1", "2026-01-01")]
    rows = [{"content": CODE_A}]
    res1, llm1 = _harvest("flip", db, items, rows, llm_map=REJECT_MAP)
    assert res1["datasets_rejected"] == 1 and llm1 == 1
    db.conn.execute(
        "UPDATE schema_map_cache SET schema_json=? WHERE dataset_id='org/ds'",
        (json.dumps(dict(REJECT_MAP, accept="true", target_col="content")),),
    )
    db.conn.commit()
    items[0] = _DS("org/ds", "sha2", "2026-02-01")
    res2, llm2 = _harvest("flip", db, items, rows)
    check("(i)", "TRUTHFULNESS FLAG: coercible 'true' accept in a tampered cache row flips REJECT->ACCEPT "
                 "with zero LLM calls (same leniency as a tampered LLM reply)",
          res2["schema_cache_hits"] == 1 and llm2 == 0
          and db.dataset_row("org/ds", "python")["status"] == "HARVESTED",
          f"hits={res2['schema_cache_hits']} llm={llm2} "
          f"status={db.dataset_row('org/ds','python')['status']}")
    db.close()


# ------------------------------------------------------- (ii) category scope
def sec_ii_category_scope() -> None:
    db = _db("catscope")
    items = [_DS("org/ds", "sha1", "2026-01-01")]
    rows = [{"content": CODE_A}]
    calls = {"llm": 0}

    def loader(ds_id, split="train", streaming=True):
        return iter([dict(r) for r in rows])

    def llm_py(**kwargs):
        calls["llm"] += 1
        return dict(ACCEPT_MAP)

    gh.ask_gemma_schema_map = llm_py
    gh.harvest_category("python", {"search_query": "q", "modality": "code"},
                        _cfg("catscope-py"), _EnrichedAPI(items), db, dataset_loader=loader)

    def llm_fq(**kwargs):
        calls["llm"] += 1
        return dict(REJECT_MAP)

    gh.ask_gemma_schema_map = llm_fq
    gh.harvest_category("factual_qa", {"search_query": "q", "modality": "text"},
                        _cfg("catscope-fq"), _EnrichedAPI(items), db, dataset_loader=loader)

    py_rows, fq_rows = _rows(db, "python"), _rows(db, "factual_qa")
    check("(ii)", "each category cached independently (2 rows, same dataset+fingerprint)",
          len(py_rows) == 1 and len(fq_rows) == 1 and py_rows[0][2] == fq_rows[0][2],
          f"py={[(r[0], r[2], json.loads(r[3])['accept']) for r in py_rows]} "
          f"fq={[(r[0], r[2], json.loads(r[3])['accept']) for r in fq_rows]}")
    check("(ii)", "category-scoped verdicts differ (python accept / factual_qa reject)",
          json.loads(py_rows[0][3])["accept"] is True
          and json.loads(fq_rows[0][3])["accept"] is False, "")
    check("(ii)", "DB rows are category-scoped too",
          db.dataset_row("org/ds", "python")["status"] == "HARVESTED"
          and db.dataset_row("org/ds", "factual_qa")["status"] == "REJECTED_BY_GEMMA",
          f"py={db.dataset_row('org/ds','python')['status']} "
          f"fq={db.dataset_row('org/ds','factual_qa')['status']}")

    before = calls["llm"]
    items[0] = _DS("org/ds", "sha2", "2026-02-01")
    res_py = gh.harvest_category("python", {"search_query": "q", "modality": "code"},
                                 _cfg("catscope-py"), _EnrichedAPI(items), db, dataset_loader=loader)
    res_fq = gh.harvest_category("factual_qa", {"search_query": "q", "modality": "text"},
                                 _cfg("catscope-fq"), _EnrichedAPI(items), db, dataset_loader=loader)
    check("(ii)", "version bump: both categories HIT their own cached verdict, 0 new LLM calls",
          res_py["schema_cache_hits"] == 1 and res_fq["schema_cache_hits"] == 1
          and calls["llm"] == before
          and db.dataset_row("org/ds", "python")["status"] == "HARVESTED"
          and db.dataset_row("org/ds", "factual_qa")["status"] == "REJECTED_BY_GEMMA",
          f"llm_before={before} llm_after={calls['llm']} "
          f"py_hits={res_py['schema_cache_hits']} fq_hits={res_fq['schema_cache_hits']}")
    db.close()


# ----------------------------------------------------- (iii) stream shape
class _SpyStream:
    def __init__(self, rows, events, tag):
        self.rows = list(rows)
        self.events = events
        self.tag = tag
        self.pulled = 0
        self.closed = 0

    def __iter__(self):
        for row in self.rows:
            self.pulled += 1
            yield row

    def close(self):
        self.closed += 1
        self.events.append(("close", self.tag))


def _shape_run(tag, rows, items, db, max_samples=50):
    events: List[tuple] = []
    streams: List[_SpyStream] = []
    llm_calls = {"n": 0}

    def loader(ds_id, split="train", streaming=True):
        t = f"s{len(streams) + 1}"
        st = _SpyStream(rows, events, t)
        streams.append(st)
        events.append(("open", t))
        return st

    def llm(**kwargs):
        llm_calls["n"] += 1
        events.append(("llm",))
        return dict(ACCEPT_MAP)

    gh.ask_gemma_schema_map = llm
    res1 = gh.harvest_category("python", {"search_query": "q", "modality": "code"},
                                _cfg(tag, max_samples=max_samples), _EnrichedAPI(items), db,
                                dataset_loader=loader)
    miss_events = list(events)
    miss_payload = _payload(db, "org/spy")
    miss_llm = llm_calls["n"]
    events.clear()
    streams.clear()
    items[0] = _DS("org/spy", "sha2", "2026-02-01")
    res2 = gh.harvest_category("python", {"search_query": "q", "modality": "code"},
                                _cfg(tag, max_samples=max_samples), _EnrichedAPI(items), db,
                                dataset_loader=loader)
    return {
        "miss_events": miss_events, "hit_events": list(events),
        "miss_payload": miss_payload, "hit_payload": _payload(db, "org/spy"),
        "miss_llm": miss_llm, "hit_llm": llm_calls["n"],
        "res1": res1, "res2": res2, "streams": streams,
    }


def sec_iii_stream_shape() -> None:
    rows = [
        {"content": f"def f{i}(x):\n    \"\"\"Doc {i}.\"\"\"\n    val = x + {i}\n    return val\n"}
        for i in range(10)
    ]
    db = _db("shape")
    items = [_DS("org/spy", "sha1", "2026-01-01")]
    out = _shape_run("shape", rows, items, db)
    check("(iii)", "MISS path shape: open -> close -> llm -> open -> close",
          out["miss_events"] == [("open", "s1"), ("close", "s1"), ("llm",), ("open", "s2"), ("close", "s2")],
          str(out["miss_events"]))
    check("(iii)", "HIT path shape: open -> close -> (NO llm) -> open -> close",
          out["hit_events"] == [("open", "s1"), ("close", "s1"), ("open", "s2"), ("close", "s2")],
          str(out["hit_events"]))
    check("(iii)", "HIT path made zero additional LLM calls",
          out["hit_llm"] == out["miss_llm"] == 1, f"miss={out['miss_llm']} hit={out['hit_llm']}")
    check("(iii)", "rows_scanned identical hit-vs-miss (cache-independent scan)",
          out["miss_payload"].get("rows_scanned") == out["hit_payload"].get("rows_scanned") == 10,
          f"miss={out['miss_payload'].get('rows_scanned')} hit={out['hit_payload'].get('rows_scanned')}")
    check("(iii)", "cache-hit path re-opened a FRESH bulk stream (preview iterator not reused)",
          len(out["streams"]) == 2 and out["streams"][1].pulled == 10,
          f"streams={len(out['streams'])} pulls={[s.pulled for s in out['streams']]}")
    check("(iii)", "hit counters: hits=1 misses=0 on run 2",
          out["res2"]["schema_cache_hits"] == 1 and out["res2"]["schema_cache_misses"] == 0,
          f"hits={out['res2']['schema_cache_hits']} misses={out['res2']['schema_cache_misses']}")
    db.close()

    # truncation: rows that yield NO records -> the scan hits its cap -> truncated True
    trunc_rows = [{"content": "not python code at all"} for _ in range(40)]
    db2 = _db("shape-trunc")
    items2 = [_DS("org/spy", "sha1", "2026-01-01")]
    out2 = _shape_run("shape-trunc", trunc_rows, items2, db2, max_samples=2)
    check("(iii)", "truncated flag: True on BOTH paths for a capped catalog (cache-independent)",
          out2["miss_payload"].get("truncated") is True
          and out2["hit_payload"].get("truncated") is True,
          f"miss={out2['miss_payload'].get('truncated')} hit={out2['hit_payload'].get('truncated')}")
    check("(iii)", "rows_scanned identical hit-vs-miss on the capped catalog",
          out2["miss_payload"].get("rows_scanned") == out2["hit_payload"].get("rows_scanned"),
          f"miss={out2['miss_payload'].get('rows_scanned')} hit={out2['hit_payload'].get('rows_scanned')}")
    db2.close()


# ------------------------------------------------------ (iv) license gate
def sec_iv_license() -> None:
    db = _db("license")
    items = [_DS("org/gpl", "sha1", "2026-01-01", card_data=_Card("gpl-3.0"))]
    cfg = _cfg("license", license_allowlist=["mit"])
    calls = {"llm": 0}

    def loader(ds_id, split="train", streaming=True):
        return iter([{"content": CODE_A}])

    def llm(**kwargs):
        calls["llm"] += 1
        return dict(ACCEPT_MAP)

    gh.ask_gemma_schema_map = llm
    res = gh.harvest_category("python", {"search_query": "q", "modality": "code"},
                              cfg, _EnrichedAPI(items), db, dataset_loader=loader)
    check("(iv)", "LICENSE_BLOCKED: 0 cache hits, 0 cache misses, 0 LLM calls, no cache row",
          res["license_blocked"] == 1 and res["schema_cache_hits"] == 0
          and res["schema_cache_misses"] == 0 and calls["llm"] == 0 and _rows(db) == [],
          f"blocked={res['license_blocked']} hits={res['schema_cache_hits']} "
          f"misses={res['schema_cache_misses']} llm={calls['llm']} rows={_rows(db)}")
    items[0] = _DS("org/gpl", "sha2", "2026-02-01", card_data=_Card("gpl-3.0"))
    res2 = gh.harvest_category("python", {"search_query": "q", "modality": "code"},
                               cfg, _EnrichedAPI(items), db, dataset_loader=loader)
    check("(iv)", "LICENSE_BLOCKED on a version bump: still 0/0 counters, no cache row, no LLM call",
          res2["schema_cache_hits"] == 0 and res2["schema_cache_misses"] == 0
          and calls["llm"] == 0 and _rows(db) == [],
          f"hits={res2['schema_cache_hits']} misses={res2['schema_cache_misses']} llm={calls['llm']}")
    db.close()


# ------------------------------------------------- (v) failure caching
def sec_v_failures() -> None:
    """(v) SCHEMA_INVALID / GEMMA_ERROR cache nothing and retry naturally."""
    # (v-a) the REAL ask_gemma_schema_map path: an invalid reply -> SchemaMapError
    db = _db("fail")
    items = [_DS("org/ds", "sha1", "2026-01-01")]
    http = {"n": 0}
    gh.ask_gemma_schema_map = REAL_ASK

    def bad_chat(model, base_url, api_key, messages, **kw):
        http["n"] += 1
        return '{"accept": "maybe", "target_col": "content"}'

    gh._gemma_chat_completion = bad_chat
    res1 = gh.harvest_category("python", {"search_query": "q", "modality": "code"},
                               _cfg("fail"), _EnrichedAPI(items), db,
                               dataset_loader=lambda ds_id, split="train", streaming=True:
                               iter([{"content": CODE_A}]))
    check("(v)", "SCHEMA_INVALID (REAL llm path): cache table empty, status SCHEMA_INVALID, no cache row",
          res1["schema_invalid"] == 1 and _rows(db) == []
          and db.dataset_row("org/ds", "python")["status"] == "SCHEMA_INVALID",
          f"schema_invalid={res1['schema_invalid']} rows={_rows(db)} "
          f"status={db.dataset_row('org/ds','python')['status']} http={http['n']}")
    check("(v)", "SCHEMA_INVALID (REAL llm path): the LLM was consulted (reply + repair attempt) "
                 "and NOTHING cached",
          http["n"] >= 1 and res1["schema_cache_misses"] == 1 and _rows(db) == [],
          f"http={http['n']} misses={res1['schema_cache_misses']}")
    http["n"] = 0
    res2 = gh.harvest_category("python", {"search_query": "q", "modality": "code"},
                               _cfg("fail"), _EnrichedAPI(items), db,
                               dataset_loader=lambda ds_id, split="train", streaming=True:
                               iter([{"content": CODE_A}]))
    check("(v)", "SCHEMA_INVALID retry: LLM re-consulted (no cache interference), still nothing cached",
          http["n"] >= 1 and res2["schema_cache_misses"] == 1 and _rows(db) == [],
          f"http={http['n']} misses={res2['schema_cache_misses']} rows={_rows(db)}")
    gh._gemma_chat_completion = REAL_CHAT
    db.close()

    # (v-b) injected SchemaMapError (the coder's own test shape)
    db2 = _db("fail-inj")
    res3, llm3 = _harvest("fail-inj", db2, items, [{"content": CODE_A}],
                          llm_exc=gh.SchemaMapError("reply is not valid JSON: boom"))
    check("(v)", "injected SchemaMapError: SCHEMA_INVALID, cache table empty, no cache row",
          res3["schema_invalid"] == 1 and _rows(db2) == []
          and db2.dataset_row("org/ds", "python")["status"] == "SCHEMA_INVALID",
          f"schema_invalid={res3['schema_invalid']} rows={_rows(db2)} llm={llm3}")
    db2.close()

    # (v-c) GEMMA_ERROR
    db3 = _db("fail-gem")
    res4, llm4 = _harvest("fail-gem", db3, items, [{"content": CODE_A}],
                          llm_exc=RuntimeError("connection refused"))
    check("(v)", "GEMMA_ERROR: cache table empty, status GEMMA_ERROR",
          _rows(db3) == [] and db3.dataset_row("org/ds", "python")["status"] == "GEMMA_ERROR"
          and res4["schema_cache_misses"] == 1,
          f"rows={_rows(db3)} status={db3.dataset_row('org/ds','python')['status']} "
          f"misses={res4['schema_cache_misses']} llm={llm4}")
    check("(v)", "R-5 backoff semantics unchanged (GEMMA_ERROR + unchanged sha -> not eligible)",
          db3.needs_harvest("org/ds", "python", "sha1", "2026-01-01") is False, "")
    db3.close()


# ------------------------------------------------------ (vii) fingerprint
def sec_vii_fingerprint() -> None:
    fp = gh._column_fingerprint
    check("(vii)", "order-only permutation -> same key",
          fp({"b", "a"}) == fp(["a", "b"]) == fp(iter(["b", "a"])), "")
    check("(vii)", "delimiter-collision class stays distinct",
          fp({"a,b", "c"}) != fp({"a", "b,c"}), "")
    check("(vii)", "unicode column names: distinct + stable",
          fp({"caf\u00e9", "\u00e9l\u00e8ve"}) != fp({"cafe", "eleve"})
          and fp({"caf\u00e9"}) == fp({"caf\u00e9"}),
          fp({"caf\u00e9", "\u00e8l\u00e8ve"}))
    check("(vii)", "superset/subset -> different keys",
          fp({"a", "b"}) != fp({"a"}) and fp({"a", "b", "c"}) != fp({"a", "b"}), "")
    db = _db("fp-uni")
    items = [_DS("org/uni", "sha1", "2026-01-01")]
    res, llm = _harvest("fp-uni", db, items, [{"contenu": CODE_A, "\u00e9l\u00e8ve": "x"}],
                        llm_map=dict(ACCEPT_MAP, target_col="contenu"))
    items[0] = _DS("org/uni", "sha2", "2026-02-01")
    res2, llm2 = _harvest("fp-uni", db, items, [{"contenu": CODE_A, "\u00e9l\u00e8ve": "x"}],
                          llm_map=dict(ACCEPT_MAP, target_col="contenu"))
    check("(vii)", "unicode columns end-to-end: same key -> cache hit, 0 new LLM calls",
          res2["schema_cache_hits"] == 1 and llm2 == 0,
          f"hits={res2['schema_cache_hits']} llm {llm}->{llm2} "
          f"key={_rows(db)[0][2] if _rows(db) else None}")
    db.close()

    # empty-column preview edge: EMPTY_DATASET path (no rows at all)
    db2 = _db("fp-empty")
    items2 = [_DS("org/empty", "sha1", "2026-01-01")]
    calls = {"llm": 0}

    def llm2(**kwargs):
        calls["llm"] += 1
        return dict(ACCEPT_MAP)

    gh.ask_gemma_schema_map = llm2
    res3 = gh.harvest_category("python", {"search_query": "q", "modality": "code"},
                                _cfg("fp-empty"), _EnrichedAPI(items2), db2,
                                dataset_loader=lambda ds_id, split="train", streaming=True: iter([]))
    check("(vii)", "EMPTY_DATASET (no preview rows): no cache row, no counters, no LLM call, "
                   "status EMPTY_DATASET",
          db2.dataset_row("org/empty", "python")["status"] == "EMPTY_DATASET"
          and _rows(db2) == []
          and res3["schema_cache_hits"] == 0 and res3["schema_cache_misses"] == 0
          and calls["llm"] == 0,
          f"status={db2.dataset_row('org/empty','python')['status']} rows={_rows(db2)} "
          f"llm={calls['llm']}")
    db2.close()

    # rows present but WITHOUT keys -> empty key union
    db3 = _db("fp-nokeys")
    items3 = [_DS("org/nokeys", "sha1", "2026-01-01")]
    res4, llm4 = _harvest("fp-nokeys", db3, items3, [{}], llm_map=REJECT_MAP)
    check("(vii)", "key-less preview rows: empty fingerprint '[]', verdict still consulted, no crash",
          res4["schema_cache_misses"] == 1 and len(_rows(db3)) == 1
          and _rows(db3)[0][2] == "[]",
          f"misses={res4['schema_cache_misses']} rows={_rows(db3)}")
    db3.close()


# ------------------------------------------------------ (viii) counters
def sec_viii_counters() -> None:
    db = _db("counters")
    items = [_DS("org/a", "sha1", "2026-01-01"), _DS("org/b", "sha1", "2026-01-01")]
    res, _ = _harvest("counters", db, items, [{"content": CODE_A}])
    check("(viii)", "counters are ints (bounded scalars), not strings/collections",
          isinstance(res["schema_cache_hits"], int)
          and isinstance(res["schema_cache_misses"], int)
          and not isinstance(res["schema_cache_hits"], bool),
          f"hits={res['schema_cache_hits']!r} misses={res['schema_cache_misses']!r}")
    check("(viii)", "hits+misses == datasets that consulted the verdict",
          res["schema_cache_hits"] + res["schema_cache_misses"]
          == res["datasets_checked"] - res["datasets_skipped"] - res["license_blocked"],
          f"hits={res['schema_cache_hits']} misses={res['schema_cache_misses']} "
          f"checked={res['datasets_checked']} skipped={res['datasets_skipped']} "
          f"blocked={res['license_blocked']}")
    r12_shape = {
        "category", "datasets_checked", "datasets_skipped", "datasets_harvested",
        "datasets_rejected", "train_rows", "eval_rows", "quarantined",
        "duplicates_skipped", "cross_category_duplicates", "datasets_dup_only",
        "schema_invalid", "harvested_empty", "yield_exhausted", "error_exhausted",
        "license_blocked", "staging_warnings", "discovery_errors",
    }
    check("(viii)", "category summary = R-12 shape + exactly the 2 new counters",
          set(res) == r12_shape | {"schema_cache_hits", "schema_cache_misses"},
          f"extra={sorted(set(res) - r12_shape)} missing={sorted(r12_shape - set(res))}")
    db.close()


# -------------------------------------------------------- (ix) taxonomy
def sec_ix_taxonomy() -> None:
    check("(ix)", "_KNOWN_STATUS_CODES still has exactly 11 entries",
          len(gh._KNOWN_STATUS_CODES) == 11, str(sorted(gh._KNOWN_STATUS_CODES)))
    src = (REPO / "gemma_dataset_harvester.py").read_text(encoding="utf-8")

    def make(tag, use_cache):
        db = _db(tag)
        items = [_DS("org/r", "sha1", "2026-01-01")]
        gh.ask_gemma_schema_map = lambda **kw: dict(REJECT_MAP)
        gh.harvest_category("python", {"search_query": "q", "modality": "code"},
                            _cfg(tag), _EnrichedAPI(items), db,
                            dataset_loader=lambda ds_id, split="train", streaming=True:
                            iter([{"content": CODE_A}]))
        if use_cache:
            items[0] = _DS("org/r", "sha2", "2026-02-01")
            gh.harvest_category("python", {"search_query": "q", "modality": "code"},
                                _cfg(tag), _EnrichedAPI(items), db,
                                dataset_loader=lambda ds_id, split="train", streaming=True:
                                iter([{"content": CODE_A}]))
        row = db.dataset_row("org/r", "python")
        status = row["status"]
        payload = json.loads(row["schema_json"])
        db.close()
        return status, payload

    llm_status, llm_payload = make("tax-llm", False)
    cache_status, cache_payload = make("tax-cache", True)
    check("(ix)", "REJECTED_BY_GEMMA via cache == via LLM (status + schema_json identical)",
          llm_status == cache_status == "REJECTED_BY_GEMMA" and llm_payload == cache_payload,
          f"llm=({llm_status}, {llm_payload}) cache=({cache_status}, {cache_payload})")

    def make_accept(tag, use_cache):
        """Run 1 (sha1) then Run 2 (sha2). use_cache=True -> run 2 is a cache
        HIT; use_cache=False -> the cache row is DELETED before run 2 so run 2
        takes the LLM path. Both runs are otherwise identical (same sha2
        re-harvest over the same corpus), so the recorded payloads are
        directly comparable."""
        db = _db(tag)
        items = [_DS("org/a", "sha1", "2026-01-01")]
        gh.ask_gemma_schema_map = lambda **kw: dict(ACCEPT_MAP)
        gh.harvest_category("python", {"search_query": "q", "modality": "code"},
                            _cfg(tag), _EnrichedAPI(items), db,
                            dataset_loader=lambda ds_id, split="train", streaming=True:
                            iter([{"content": CODE_A}]))
        if not use_cache:
            db.conn.execute("DELETE FROM schema_map_cache")
            db.conn.commit()
        items[0] = _DS("org/a", "sha2", "2026-02-01")
        res = gh.harvest_category("python", {"search_query": "q", "modality": "code"},
                                  _cfg(tag), _EnrichedAPI(items), db,
                                  dataset_loader=lambda ds_id, split="train", streaming=True:
                                  iter([{"content": CODE_A}]))
        row = db.dataset_row("org/a", "python")
        status, payload = row["status"], json.loads(row["schema_json"])
        hits, misses = res["schema_cache_hits"], res["schema_cache_misses"]
        db.close()
        return status, payload, hits, misses

    a_llm = make_accept("tax-acc-llm", False)
    a_cache = make_accept("tax-acc-cache", True)
    check("(ix)", "HARVESTED via cache == via LLM over the SAME sha2 re-harvest "
                  "(status + schema_json identical)",
          a_llm[0] == a_cache[0] == "HARVESTED" and a_llm[1] == a_cache[1]
          and a_llm[2] == 0 and a_llm[3] == 1 and a_cache[2] == 1 and a_cache[3] == 0,
          f"llm=(status={a_llm[0]}, hits={a_llm[2]}, misses={a_llm[3]}, "
          f"payload={a_llm[1]}) cache=(status={a_cache[0]}, hits={a_cache[2]}, "
          f"misses={a_cache[3]}, payload={a_cache[1]})")
    check("(ix)", "no CACHE_* / SCHEMA_CACHED status token introduced",
          "CACHE_HIT" not in src and "CACHE_MISS" not in src and "SCHEMA_CACHED" not in src, "")
    check("(ix)", "cache counters are not wired into _STATUS_SUMMARY_KEYS (no 12th status)",
          "schema_cache" not in " ".join(gh._STATUS_SUMMARY_KEYS.keys()), "")


# ------------------------------------------------------- (x) signature
def sec_x_signature() -> None:
    sig = inspect.signature(gh.parse_schema_map)
    param = sig.parameters["preview_columns"]
    check("(x)", "preview_columns has NO default (required)",
          param.default is inspect.Parameter.empty, str(sig))
    check("(x)", "preview_columns is POSITIONAL_OR_KEYWORD (not keyword-only)",
          param.kind is inspect.Parameter.POSITIONAL_OR_KEYWORD, str(param.kind))
    try:
        gh.parse_schema_map('{"accept": true, "target_col": "content"}')
        check("(x)", "one-arg call raises TypeError", False, "no TypeError raised")
    except TypeError as exc:
        check("(x)", "one-arg call raises TypeError", True, str(exc))
    except Exception as exc:  # pragma: no cover
        check("(x)", "one-arg call raises TypeError", False, repr(exc))
    check("(x)", "keyword form parse_schema_map(raw, preview_columns=...) still works",
          gh.parse_schema_map({"accept": True, "target_col": "content"},
                               preview_columns={"content"})["accept"] is True, "")
    check("(x)", "positional form still works",
          gh.parse_schema_map({"accept": True, "target_col": "content"}, {"content"})["accept"] is True, "")
    check("(x)", "explicit None escape hatch still works (R-1 checks rely on it)",
          gh.parse_schema_map({"accept": True, "target_col": "made_up"}, None)["target_col"] == "made_up", "")

    offenders = []
    for path in [REPO / "gemma_dataset_harvester.py"] + sorted((REPO / "tests").glob("*.py")):
        text = path.read_text(encoding="utf-8")
        for m in re.finditer(r"parse_schema_map\s*\(", text):
            start = m.end() - 1
            depth = 0
            idx = start
            while idx < len(text):
                if text[idx] == "(":
                    depth += 1
                elif text[idx] == ")":
                    depth -= 1
                    if depth == 0:
                        break
                idx += 1
            inner = text[start + 1:idx]
            d = 0
            commas = 0
            instr = None
            for ch in inner:
                if instr:
                    if ch == instr:
                        instr = None
                    continue
                if ch in "\"'":
                    instr = ch
                elif ch in "([{":
                    d += 1
                elif ch in ")]}":
                    d -= 1
                elif ch == "," and d == 0:
                    commas += 1
            nargs = 1 if not inner.strip() else commas + 1
            if nargs < 2:
                line_no = text[: m.start()].count("\n") + 1
                ctx = text[max(0, m.start() - 200): m.start()].splitlines()
                ctx = ctx[-3:] if len(ctx) >= 3 else ctx
                # an intentional one-arg call inside pytest.raises(TypeError)
                if any("pytest.raises(TypeError)" in c for c in ctx):
                    continue
                offenders.append(f"{path.name}:{line_no}: parse_schema_map({inner.strip()[:40]})")
    check("(x)", "every parse_schema_map caller passes preview_columns (module + tests; "
                 "the single intentional 1-arg call is inside pytest.raises(TypeError))",
          not offenders, "; ".join(offenders) or "no offenders")


# ------------------------------------------------------ (xi) scope
def sec_xi_scope() -> None:
    out = subprocess.run(["git", "-C", str(REPO), "diff", "2902a06", "--name-only"],
                         capture_output=True, text=True).stdout.strip().splitlines()
    expected = {"gemma_dataset_harvester.py", "tests/test_remediation_r6.py", "tests/test_remediation_r8.py"}
    check("(xi)", "tracked diff confined to the 3 expected modified paths",
          set(out) == expected, str(out))
    diff = subprocess.run(["git", "-C", str(REPO), "diff", "2902a06", "--",
                           "gemma_dataset_harvester.py"], capture_output=True, text=True).stdout
    added = "\n".join(l[1:] for l in diff.splitlines()
                      if l.startswith("+") and not l.startswith("+++"))
    fenced = [
        "def _migrate_legacy_tree", "def _reconcile_staging_versions", "def _compact_category",
        "def slice_python_functions", "def revise_category", "def audit_python_record",
        "def revise_python_record", "def _license_allowed", "def normalize_row",
        "def ask_gemma_schema_map", "def needs_harvest", "def record_result",
        "def _coerce_llm_bool", "def _coerce_llm_column",
    ]
    touched = [s for s in fenced if s in added]
    check("(xi)", "no fenced function DEFINITION touched "
                  "(staging/compaction/slicer/revision/license/normalize/ask/needs_harvest/record_result/coerce)",
          not touched, str(touched))
    new_imports = re.findall(r"^\+\s*(?:import|from)\s+\S+", added, flags=re.M)
    check("(xi)", "no new import statements added", not new_imports, str(new_imports))
    for path in ("requirements.txt", "categories.yaml", "qa_qc/probe_findings.py"):
        d = subprocess.run(["git", "-C", str(REPO), "diff", "2902a06", "--", path],
                           capture_output=True, text=True).stdout
        check("(xi)", f"{path} byte-identical", d.strip() == "", d[:200])
    # HARVESTER_VERSION unchanged
    check("(xi)", "HARVESTER_VERSION still 0.9.0-r10",
          gh.HARVESTER_VERSION == "0.9.0-r10", gh.HARVESTER_VERSION)
    # R-3 harvest-site re-validation still present and DOWNSTREAM of the cache block
    tree = ast.parse((REPO / "gemma_dataset_harvester.py").read_text(encoding="utf-8"))
    fn = None
    for node in ast.walk(tree):
        if isinstance(node, ast.FunctionDef) and node.name == "harvest_category":
            fn = node
            break
    src_lines = (REPO / "gemma_dataset_harvester.py").read_text(encoding="utf-8").splitlines()
    r3_line = None
    for i, l in enumerate(src_lines, 1):
        if "target_col = schema_map.get(\"target_col\")" in l:
            r3_line = i
            break
    cache_line = None
    for i, l in enumerate(src_lines, 1):
        if "cached_raw = state_db.lookup_schema_map" in l:
            cache_line = i
            break
    check("(xi)", "R-3 harvest-site re-validation still present and DOWNSTREAM of the cache lookup",
          r3_line is not None and cache_line is not None and r3_line > cache_line,
          f"cache_lookup_line={cache_line} r3_revalidation_line={r3_line}")
    # and it is NOT nested inside an `if cache_hit:` branch
    nested = False
    if fn is not None:
        for node in ast.walk(fn):
            if isinstance(node, ast.If):
                t = ast.dump(node.test)
                if "cache_hit" in t:
                    for sub in ast.walk(node):
                        if isinstance(sub, ast.Assign) and any(
                            getattr(x, "id", "") == "target_col" for x in sub.targets
                        ):
                            nested = True
    check("(xi)", "R-3 re-validation is NOT inside an `if cache_hit` branch (runs on BOTH paths)",
          not nested, "")


# ------------------------------------------- (A) acceptance judgement
def _write_config(tmp: Path, categories=None, name="categories.yaml") -> str:
    cfg = {
        "harvester": {
            "top_k": 20,
            "max_samples_per_dataset": 2,
            "eval_holdout_ratio": 0.25,
            "output_dir": str(tmp / "out"),
            "state_db": str(tmp / "state.db"),
            "license_missing_policy": "allow",
            "license_allowlist": ["mit"],
            "local_llm": {"model": "gemma3:12b", "base_url": "http://127.0.0.1:1/v1", "api_key": "local"},
        },
        "categories": categories or {"python": {"search_query": "python code", "modality": "code"}},
    }
    p = tmp / name
    p.write_text(json.dumps(cfg), encoding="utf-8")
    return str(p)


def _install_run_doubles(items, streams):
    """Install run()-level doubles; returns a counter of HTTP-level LLM calls.

    The REAL ask_gemma_schema_map is restored so that the count is measured
    at the HTTP boundary (_gemma_chat_completion), i.e. it counts real LLM
    round trips, not just wrapper calls.
    """
    http = {"n": 0}
    gh.ask_gemma_schema_map = REAL_ASK

    def chat(model, base_url, api_key, messages, **kw):
        http["n"] += 1
        return json.dumps(ACCEPT_MAP)

    gh._gemma_chat_completion = chat
    gh.HfApi = lambda: _EnrichedAPI(items)

    def loader(ds_id, split="train", streaming=True):
        return iter([dict(r) for r in streams[ds_id]])

    gh.hf_load_dataset = loader
    return http


CODE_B = "def mul(a, b):\n    \"\"\"Multiply two numbers.\"\"\"\n    total = a * b\n    return total\n"


def sec_A_acceptance() -> None:
    """(A) BOTH readings of "second run with identical columns makes 0 LLM calls"."""
    # ---------------- A1: literal identical second run ----------------
    tmp = TMP / "acc-identical"
    tmp.mkdir(parents=True, exist_ok=True)
    items = [_DS("org/one", "sha1", "2026-01-01"), _DS("org/two", "sha1", "2026-01-01")]
    streams = {"org/one": [{"content": CODE_A}], "org/two": [{"content": CODE_B}]}
    http = _install_run_doubles(items, streams)
    cfg_path = _write_config(tmp)
    gh.run(["--config", cfg_path])
    m1 = json.loads((tmp / "out" / "harvest_manifest.json").read_text(encoding="utf-8"))
    http1 = http["n"]
    gh.run(["--config", cfg_path])
    m2 = json.loads((tmp / "out" / "harvest_manifest.json").read_text(encoding="utf-8"))
    http2 = http["n"]
    s1, s2 = m1["categories"][0], m2["categories"][0]
    check("(A)", "A1 identical second run: 0 NEW LLM (HTTP) calls",
          http2 - http1 == 0, f"run1={http1} run2={http2} delta={http2 - http1}")
    check("(A)", "A1 identical second run: SKIP-driven "
                 "(datasets_skipped=2, counters 0/0, verdict block never reached)",
          s2["datasets_skipped"] == 2 and s2["schema_cache_hits"] == 0
          and s2["schema_cache_misses"] == 0,
          f"skipped={s2['datasets_skipped']} hits={s2['schema_cache_hits']} "
          f"misses={s2['schema_cache_misses']}")
    check("(A)", "A1 manifest carries the counters verbatim under categories[]",
          "schema_cache_hits" in s1 and "schema_cache_misses" in s1
          and "schema_cache_hits" in s2 and "schema_cache_misses" in s2, "")
    gh._gemma_chat_completion = REAL_CHAT

    # ---------------- A2: version bump + identical columns ----------------
    tmp2 = TMP / "acc-bump"
    tmp2.mkdir(parents=True, exist_ok=True)
    items2 = [_DS("org/one", "sha1", "2026-01-01"), _DS("org/two", "sha1", "2026-01-01")]
    streams2 = {"org/one": [{"content": CODE_A}], "org/two": [{"content": CODE_B}]}
    http2s = _install_run_doubles(items2, streams2)
    cfg2 = _write_config(tmp2)
    gh.run(["--config", cfg2])
    json.loads((tmp2 / "out" / "harvest_manifest.json").read_text(encoding="utf-8"))
    h1 = http2s["n"]
    items2[0] = _DS("org/one", "sha2", "2026-02-01")
    items2[1] = _DS("org/two", "sha2", "2026-02-01")
    gh.run(["--config", cfg2])
    m_2 = json.loads((tmp2 / "out" / "harvest_manifest.json").read_text(encoding="utf-8"))
    h2 = http2s["n"]
    s_2 = m_2["categories"][0]
    check("(A)", "A2 version bump + identical columns: 0 NEW LLM (HTTP) calls",
          h2 - h1 == 0, f"run1={h1} run2={h2} delta={h2 - h1}")
    check("(A)", "A2 version bump + identical columns: CACHE-driven "
                 "(hits=2, misses=0, harvested=2, skipped=0)",
          s_2["schema_cache_hits"] == 2 and s_2["schema_cache_misses"] == 0
          and s_2["datasets_harvested"] == 2 and s_2["datasets_skipped"] == 0,
          f"hits={s_2['schema_cache_hits']} misses={s_2['schema_cache_misses']} "
          f"harvested={s_2['datasets_harvested']} skipped={s_2['datasets_skipped']}")
    check("(A)", "A2 manifest categories[] counters are ints riding verbatim",
          isinstance(s_2["schema_cache_hits"], int) and isinstance(s_2["schema_cache_misses"], int),
          f"{s_2['schema_cache_hits']!r} {s_2['schema_cache_misses']!r}")
    by_id = {e["dataset_id"]: e for e in m_2["datasets"]}
    check("(A)", "A2 the row loops genuinely re-ran (sha bumped, rows_scanned recorded)",
          all(by_id[d]["sha"] == "sha2" and by_id[d]["rows_scanned"] == 1
              for d in ("org/one", "org/two")),
          str({d: (by_id[d].get("sha"), by_id[d].get("rows_scanned")) for d in ("org/one", "org/two")}))
    check("(A)", "manifest top-level key set unchanged vs the R-12 shape",
          set(m_2) == {"run", "categories", "datasets", "retention_policy", "records_saved_semantics"},
          f"keys={sorted(m_2)}")
    check("(A)", "manifest run{} key set unchanged vs the R-12 shape",
          set(m_2["run"]) == {"generated_at", "config", "category_scope", "mode",
                              "harvester_version", "state_schema_version", "categories_failed"},
          f"keys={sorted(m_2['run'])}")
    gh._gemma_chat_completion = REAL_CHAT


def sec_A_multicat() -> None:
    tmp = TMP / "acc-multicat"
    tmp.mkdir(parents=True, exist_ok=True)
    items = [_DS("org/one", "sha1", "2026-01-01")]
    streams = {"org/one": [{"content": CODE_A}]}
    http = _install_run_doubles(items, streams)
    cfg = _write_config(tmp, categories={
        "python": {"search_query": "python code", "modality": "code"},
        "physics": {"search_query": "physics", "modality": "text"},
    })
    gh.run(["--config", cfg])
    items[0] = _DS("org/one", "sha2", "2026-02-01")
    gh.run(["--config", cfg])
    m2 = json.loads((tmp / "out" / "harvest_manifest.json").read_text(encoding="utf-8"))
    per_cat = {c["category"]: (c["schema_cache_hits"], c["schema_cache_misses"]) for c in m2["categories"]}
    total_hits = sum(c["schema_cache_hits"] for c in m2["categories"])
    check("(A)", "two categories in one run: each accumulates its own counters "
                 "(2 hits total, 0 new LLM calls)",
          len(m2["categories"]) == 2 and total_hits == 2 and http["n"] == 2
          and all(v == (1, 0) for v in per_cat.values()),
          f"per_cat={per_cat} total_hits={total_hits} http={http['n']}")
    check("(A)", "multi-category manifest datasets[] holds both categories' rows",
          len(m2["datasets"]) == 2,
          f"datasets={[(d['dataset_id'], d.get('category')) for d in m2['datasets']]}")
    gh._gemma_chat_completion = REAL_CHAT


# ------------------------------------------------------- (vi) migration
def sec_vi_migration() -> None:
    work = TMP / "v4db"
    work.mkdir(parents=True, exist_ok=True)
    db_path = str(work / "legacy.db")
    script = work / "build_v4.py"
    script.write_text(
        f'''
import json, sys
sys.path.insert(0, r"{SCRATCH}")
import gemma_dataset_harvester as gh
assert gh.SCHEMA_VERSION == 4, gh.SCHEMA_VERSION

class _DS:
    def __init__(self, i, s, m):
        self.id, self.sha, self.last_modified, self.gated, self.card_data = i, s, m, False, None

class _API:
    def __init__(self, items): self.items = items
    def list_datasets(self, search=None, sort=None, limit=None, expand=None): return list(self.items)

cfg = {{
    "top_k": 5, "max_samples_per_dataset": 5, "eval_holdout_ratio": 0.25,
    "output_dir": r"{work / 'out'}",
    "local_llm": {{"model": "m", "base_url": "http://127.0.0.1:1/v1", "api_key": "k"}},
}}
db = gh.HarvesterStateDB(r"{db_path}")
gh.ask_gemma_schema_map = lambda **kw: {{
    "accept": True, "reason": "ok", "header_col": None, "target_col": "content",
    "test_col": None, "is_raw_code_file": True,
}}
res = gh.harvest_category(
    "python", {{"search_query": "q", "modality": "code"}}, cfg,
    _API([_DS("org/legacy", "shaL", "2026-01-01")]), db,
    dataset_loader=lambda ds_id, split="train", streaming=True: iter([{{"content": "def add(a, b):\\n    \\\"\\\"\\\"Add two numbers.\\\"\\\"\\\"\\n    total = a + b\\n    return total\\n"}}]),
)
print("PRE-FIX harvested:", res["datasets_harvested"])
print("user_version:", db.conn.execute("PRAGMA user_version").fetchone()[0])
print("tables:", sorted(r[0] for r in db.conn.execute("SELECT name FROM sqlite_master WHERE type='table'")))
db.close()
''',
        encoding="utf-8",
    )
    out = subprocess.run([sys.executable, str(script)], capture_output=True, text=True)
    check("(vi)", "pre-fix module built a REAL v4 DB (user_version=4, no cache table)",
          out.returncode == 0 and "user_version: 4" in out.stdout
          and "schema_map_cache" not in out.stdout,
          (out.stdout + out.stderr)[-900:])

    db = gh.HarvesterStateDB(db_path)
    tables = {r[0] for r in db.conn.execute("SELECT name FROM sqlite_master WHERE type='table'")}
    uv = db.conn.execute("PRAGMA user_version").fetchone()[0]
    row = db.dataset_row("org/legacy", "python")
    cols = [r[1] for r in db.conn.execute("PRAGMA table_info(harvested_datasets)")]
    check("(vi)", "new module upgrades the v4 DB: user_version=5, cache table created, "
                  "legacy row + license column intact",
          uv == 5 and "schema_map_cache" in tables and row is not None
          and row["status"] == "HARVESTED" and "license" in cols,
          f"uv={uv} tables={sorted(tables)} status={row['status'] if row else None}")
    db.store_schema_map("python", "org/legacy", '["content"]', ACCEPT_MAP)
    check("(vi)", "cache table usable right after the upgrade",
          json.loads(db.lookup_schema_map("python", "org/legacy", '["content"]')) == ACCEPT_MAP, "")
    mirrors = db.conn.execute("SELECT count(*) FROM content_category").fetchone()[0]
    idx = db.conn.execute("SELECT count(*) FROM content_index").fetchone()[0]
    db.close()
    db2 = gh.HarvesterStateDB(db_path)
    uv2 = db2.conn.execute("PRAGMA user_version").fetchone()[0]
    mirrors2 = db2.conn.execute("SELECT count(*) FROM content_category").fetchone()[0]
    check("(vi)", "content_category backfill did not duplicate on reopen (idempotent)",
          uv2 == 5 and mirrors2 == mirrors,
          f"mirrors={mirrors}->{mirrors2} content_index={idx} uv={uv}->{uv2}")
    db2.close()
    fresh = gh.HarvesterStateDB(str(TMP / "fresh5.db"))
    check("(vi)", "fresh DB created directly at schema v5",
          fresh.conn.execute("PRAGMA user_version").fetchone()[0] == 5, "")
    fresh.close()


# -------------------------------------------------------------- driver
def main() -> int:
    sections = [
        ("(i)", sec_i_poison),
        ("(i-bis)", sec_i_flip),
        ("(ii)", sec_ii_category_scope),
        ("(iii)", sec_iii_stream_shape),
        ("(iv)", sec_iv_license),
        ("(v)", sec_v_failures),
        ("(vii)", sec_vii_fingerprint),
        ("(viii)", sec_viii_counters),
        ("(ix)", sec_ix_taxonomy),
        ("(x)", sec_x_signature),
        ("(xi)", sec_xi_scope),
        ("(A)", sec_A_acceptance),
        ("(A-multicat)", sec_A_multicat),
        ("(vi)", sec_vi_migration),
    ]
    for name, fn in sections:
        print(f"\n===== section {name} =====")
        try:
            fn()
        except Exception:
            check(name, f"section {name} raised", False, traceback.format_exc(limit=8))
    ok = sum(1 for r in RESULTS if r["ok"])
    bad = [r for r in RESULTS if not r["ok"]]
    print(f"\n===== TOTAL: {ok}/{len(RESULTS)} checks passed =====")
    for r in bad:
        print(f"  FAIL {r['section']} :: {r['name']} -- {r['detail'][:400]}")
    out = TMP / "results.json"
    out.write_text(json.dumps(RESULTS, indent=1), encoding="utf-8")
    print(f"(results also at {out})")
    return 0 if not bad else 1


if __name__ == "__main__":
    sys.exit(main())
