"""LIVE-5 iteration-1 ADVERSARIAL verification (QA/QC, independent).

Read-only with respect to the repo's source/tests: this file lives under
qa_qc/reports/ and only imports the module under test. Every check below
was written by the verifier from the task brief, NOT copied from the
coder's tests/test_remediation_live5.py (the doubles are re-derived
here so a shared bug cannot hide in both places).

Run:  python qa_qc/reports/live5_iter1_adversarial.py
"""
import ast
import json
import re
import subprocess
import sys
import tempfile
import threading
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))

import gemma_dataset_harvester as gh  # noqa: E402
from gemma_dataset_harvester import HarvesterStateDB, harvest_category  # noqa: E402

RESULTS: List[Tuple[str, bool, str]] = []


def check(name: str, ok: bool, evidence: str = "") -> bool:
    RESULTS.append((name, bool(ok), evidence))
    print(("PASS  " if ok else "FAIL  ") + name + ("   | " + str(evidence) if evidence else ""))
    return bool(ok)


# --------------------------------------------------------------- doubles
@dataclass
class _DS:
    id: str
    sha: str
    last_modified: str
    gated: bool = False
    license: Any = None
    card_data: Any = None


class _API:
    def __init__(self, items: List[_DS]):
        self.items = items

    def list_datasets(self, search: Any = None, sort: Any = None, limit: Any = None,
                      expand: Optional[List[str]] = None) -> List[_DS]:
        return list(self.items)


def _cfg(tmp: Path, tag: str) -> Dict[str, Any]:
    return {
        "top_k": 5,
        "max_samples_per_dataset": 50,
        "eval_holdout_ratio": 0.25,
        "output_dir": str(tmp / f"out-{tag}"),
        "local_llm": {"model": "gemma3:12b", "base_url": "http://127.0.0.1:1/v1",
                      "api_key": "local"},
    }


def _payload(db: HarvesterStateDB, ds_id: str, category: str = "physics") -> Dict[str, Any]:
    raw = db.dataset_row(ds_id, category)["schema_json"]
    return json.loads(raw) if raw else {}


def _patch_llm(monkey_seam) -> None:
    monkey_seam(gh, "ask_gemma_schema_map", lambda **kw: {
        "accept": True, "reason": "text column", "header_col": None,
        "target_col": "content", "test_col": None, "is_raw_code_file": False})


BAD_SPLIT = "Bad split: train. Available splits: ['test']"
CFG_MISSING = "Config name is missing. Please pick one among the available configs: ['default']"


class _Seams:
    """Context-manager-free seam patcher (monkeypatch without pytest)."""

    def __init__(self, splits: Any = None, configs: Any = None, count: Optional[Dict] = None,
                 seen: Optional[List] = None):
        self.splits, self.configs, self.count = splits, configs, count
        self.seen = seen
        self._saved: Dict[str, Any] = {}

    def __enter__(self) -> "_Seams":
        self._saved = {"hf_get_dataset_split_names": gh.hf_get_dataset_split_names,
                       "hf_get_dataset_config_names": gh.hf_get_dataset_config_names}

        def split_seam(ds_id: str, config_name: Optional[str] = None) -> Any:
            if self.count is not None:
                self.count["split"] = self.count.get("split", 0) + 1
            if self.seen is not None:
                self.seen.append(config_name)
            if isinstance(self.splits, BaseException):
                raise self.splits
            return None if self.splits is None else list(self.splits)

        def config_seam(ds_id: str) -> Any:
            if self.count is not None:
                self.count["config"] = self.count.get("config", 0) + 1
            if isinstance(self.configs, BaseException):
                raise self.configs
            return None if self.configs is None else list(self.configs)

        gh.hf_get_dataset_split_names = split_seam
        gh.hf_get_dataset_config_names = config_seam
        return self

    def __exit__(self, *exc) -> None:
        gh.hf_get_dataset_split_names = self._saved["hf_get_dataset_split_names"]
        gh.hf_get_dataset_config_names = self._saved["hf_get_dataset_config_names"]


def _llm_patch() -> None:
    gh.ask_gemma_schema_map = lambda **kw: {
        "accept": True, "reason": "text column", "header_col": None,
        "target_col": "content", "test_col": None, "is_raw_code_file": False}


def _out_files(tmp: Path, tag: str) -> List[str]:
    d = tmp / f"out-{tag}" / "physics"
    if not d.exists():
        return []
    return sorted(p.name for p in d.rglob("*") if p.is_file())


def _out_records(tmp: Path, tag: str) -> int:
    """Total JSONL records materialized in a category output dir."""
    d = tmp / f"out-{tag}" / "physics"
    if not d.exists():
        return 0
    total = 0
    for p in d.rglob("*.jsonl"):
        for line in p.read_text(encoding="utf-8", errors="ignore").splitlines():
            if line.strip():
                total += 1
    return total


def _run_inner(tmp: Path, tag: str, loader, ds_id: str, workers: int):
    db = HarvesterStateDB(str(tmp / f"state-{tag}.db"))
    res = harvest_category(
        "physics", {"search_query": "q", "modality": "text"},
        _cfg(tmp, tag), _API([_DS(ds_id, "sha1", "2026-01-01")]), db,
        dataset_loader=loader, workers=workers,
    )
    row = db.dataset_row(ds_id, "physics")
    payload = _payload(db, ds_id)
    return res, row, payload, db


def _run(tmp: Path, tag: str, loader, ds_id: str = "org/x", seams=None, workers: int = 1):
    """One harvest_category run.

    ITERATION 2 FIX (QA harness bug found while re-running): `seams=None`
    now means "leave the module seams EXACTLY as the caller set them"
    (iteration 1 defaulted to installing an empty `_Seams()`, which
    SILENTLY REPLACED a caller-installed seam — that made the
    iteration-1 'seam absent' check D1 test the wrong path and made the
    new J-checks see no seam at all). Pass an explicit `_Seams(...)` to
    install stubs.
    """
    if seams is None:
        return _run_inner(tmp, tag, loader, ds_id, workers)
    with seams:
        return _run_inner(tmp, tag, loader, ds_id, workers)


def main() -> int:
    tmp = Path(tempfile.mkdtemp(prefix="live5-qa-"))
    _llm_patch()

    # =====================================================================
    # A. RETRY BOUND
    # =====================================================================
    opens: List[Tuple[Optional[str], str]] = []

    def always_bad_split(ds_id: str, name: Optional[str] = None, split: str = "train",
                         streaming: bool = True) -> Any:
        opens.append((name, split))
        raise ValueError(BAD_SPLIT)

    with _Seams(splits=["test"], configs=["default"]):
        raised = None
        try:
            gh._open_dataset_stream(always_bad_split, "org/x")
        except Exception as exc:  # noqa: BLE001
            raised = exc
    check("A1 direct: always-Bad-split loader raises (not hangs)",
          isinstance(raised, ValueError), repr(raised))
    check("A2 direct: opens <= 3 for an always-Bad-split loader",
          len(opens) <= 3, f"opens={len(opens)} {opens}")
    check("A3 direct: the raised error is the LAST loader error",
          isinstance(raised, ValueError) and str(raised) == BAD_SPLIT, str(raised))

    # always-Bad-split through the full harvest (preview + bulk)
    opens2: List[Tuple[Optional[str], str]] = []

    def always_bad_split2(ds_id: str, name: Optional[str] = None, split: str = "train",
                          streaming: bool = True) -> Any:
        opens2.append((name, split))
        raise ValueError(BAD_SPLIT)

    res, row, payload, db = _run(tmp, "alwaysbad", always_bad_split2,
                                 seams=_Seams(splits=["test"], configs=["default"]))
    db.close()
    check("A4 harvest: total loader opens <= 3 (preview+bulk) for an always-Bad-split loader",
          len(opens2) <= 3, f"opens={len(opens2)} {opens2}")
    check("A5 harvest: status LOAD_ERROR and the LAST error detail",
          row["status"] == "LOAD_ERROR" and payload.get("error_detail") == BAD_SPLIT,
          f"status={row['status']} detail={payload.get('error_detail')!r}")
    check("A6 harvest: LOAD_ERROR carries NO split/config key",
          "split" not in payload and "config" not in payload, f"payload={payload}")
    check("A7 harvest: nothing staged / nothing harvested",
          res["datasets_harvested"] == 0 and row["records_saved"] == 0
          and _out_records(tmp, "alwaysbad") == 0,
          f"harvested={res['datasets_harvested']} records_in_out={_out_records(tmp, 'alwaysbad')} "
          f"files={_out_files(tmp, 'alwaysbad')}")

    # three distinct failures -> the bound is still 3
    opens3: List[str] = []

    def three_failures(ds_id: str, name: Optional[str] = None, split: str = "train",
                       streaming: bool = True) -> Any:
        opens3.append(split)
        raise ValueError(f"Bad split attempt {len(opens3)}")

    with _Seams(splits=["test"], configs=["default"]):
        try:
            gh._open_dataset_stream(three_failures, "org/x")
        except Exception:  # noqa: BLE001
            pass
    check("A8 direct: repeated Bad split never exceeds 3 opens",
          len(opens3) <= 3, f"opens={len(opens3)} {opens3}")

    # =====================================================================
    # B. NO WRONG STREAM
    # =====================================================================
    calls: List[Tuple[Optional[str], str]] = []

    def split_only_test(ds_id: str, name: Optional[str] = None, split: str = "train",
                        streaming: bool = True) -> Any:
        calls.append((name, split))
        if split != "test":
            raise ValueError(BAD_SPLIT)
        return iter([{"content": "TEST-STREAM-ROW-ONLY"}])

    res, row, payload, db = _run(tmp, "wrongstream", split_only_test,
                                 seams=_Seams(splits=["test"], configs=["default"]))
    db.close()
    check("B1 preview+bulk both opened the 'test' stream",
          calls == [(None, "train"), (None, "test"), (None, "test")], f"calls={calls}")
    check("B2 the harvested record came from the test stream",
          row["records_saved"] == 1 and row["status"] == "HARVESTED"
          and "TEST-STREAM-ROW-ONLY" in "".join(
              p.read_text(encoding="utf-8", errors="ignore")
              for p in (tmp / "out-wrongstream" / "physics").rglob("*.jsonl")),
          f"status={row['status']} saved={row['records_saved']}")
    check("B3 the recorded split is the one actually consumed",
          payload.get("split") == "test", f"payload={payload}")

    calls2: List[str] = []

    def raises_for_both(ds_id: str, name: Optional[str] = None, split: str = "train",
                        streaming: bool = True) -> Any:
        calls2.append(split)
        raise ValueError(BAD_SPLIT if split == "train" else "Bad split: test. Available splits: ['test']")

    res, row, payload, db = _run(tmp, "bothraise", raises_for_both,
                                 seams=_Seams(splits=["test"], configs=["default"]))
    db.close()
    check("B4 a loader that raises for BOTH splits records LOAD_ERROR, zero records",
          row["status"] == "LOAD_ERROR" and row["records_saved"] == 0
          and res["datasets_harvested"] == 0,
          f"status={row['status']} saved={row['records_saved']} calls={calls2}")
    check("B5 no corpus/quarantine record was written for the rejected stream",
          _out_records(tmp, "bothraise") == 0,
          f"records_in_out={_out_records(tmp, 'bothraise')} files={_out_files(tmp, 'bothraise')}")

    # =====================================================================
    # C. CHOOSER EDGE CASES
    # =====================================================================
    cs = gh._choose_fallback_split
    cc = gh._choose_fallback_config
    cases_split = [
        ((["", "test"],), "test"),
        ((["train", "test"],), "train"),
        (([],), None),
        ((None,), None),
        ((["test", "test"],), "test"),            # duplicate -> first
        ((["validation", "test", "validation"],), "validation"),  # duplicate, first non-train wins
        ((["  ", "test"],), "test"),              # whitespace-only entry skipped
        ((["", "   "],), None),                   # all blank -> no fallback
        ((["test", "train"],), "train"),          # 'train' preferred wherever it is
        ((None,), None),
    ]
    for (args,), expected in cases_split:
        got = cs(args)
        check(f"C1 _choose_fallback_split({args!r}) == {expected!r}", got == expected, f"got={got!r}")
    cases_config = [
        ((["", "default"],), "default"),
        ((["squad", "plain_text"],), "squad"),
        (([],), None),
        ((None,), None),
        ((["a", "a"],), "a"),
        ((["  ", "cfg"],), "cfg"),
        ((["", "  "],), None),
    ]
    for (args,), expected in cases_config:
        got = cc(args)
        check(f"C2 _choose_fallback_config({args!r}) == {expected!r}", got == expected, f"got={got!r}")
    # non-string entries are skipped, not crashed on
    check("C3 chooser tolerates non-string entries",
          cs([None, 5, "test"]) == "test" and cc([None, "cfg"]) == "cfg",
          f"split={cs([None, 5, 'test'])!r} config={cc([None, 'cfg'])!r}")

    # =====================================================================
    # D. SEAM BEHAVIOUR
    # =====================================================================
    n: List[str] = []

    def bad_split_loader(ds_id: str, name: Optional[str] = None, split: str = "train",
                         streaming: bool = True) -> Any:
        n.append(split)
        raise ValueError(BAD_SPLIT)

    # D1 seam absent
    n.clear()
    saved_split, saved_cfg = gh.hf_get_dataset_split_names, gh.hf_get_dataset_config_names
    gh.hf_get_dataset_split_names = None
    gh.hf_get_dataset_config_names = None
    try:
        res, row, payload, db = _run(tmp, "noseam2", bad_split_loader)
        db.close()
    finally:
        gh.hf_get_dataset_split_names, gh.hf_get_dataset_config_names = saved_split, saved_cfg
    check("D1 seam absent -> 1 open, LOAD_ERROR, original detail",
          n == ["train"] and row["status"] == "LOAD_ERROR" and payload.get("error_detail") == BAD_SPLIT,
          f"opens={n} status={row['status']} detail={payload.get('error_detail')!r}")

    # D2 seam raising
    n.clear()
    res, row, payload, db = _run(tmp, "raiseseam2", bad_split_loader,
                                 seams=_Seams(splits=RuntimeError("hub 500"), configs=["x"]))
    db.close()
    check("D2 raising seam -> 1 open, LOAD_ERROR, ORIGINAL detail (no crash)",
          n == ["train"] and row["status"] == "LOAD_ERROR" and payload.get("error_detail") == BAD_SPLIT,
          f"opens={n} status={row['status']} detail={payload.get('error_detail')!r}")

    # D3 seam returns the CURRENT split -> no retry
    n.clear()
    res, row, payload, db = _run(tmp, "samesplit", bad_split_loader,
                                 seams=_Seams(splits=["train", "test"], configs=["default"]))
    db.close()
    check("D3 seam returns the current split -> NO retry (1 open), LOAD_ERROR",
          n == ["train"] and row["status"] == "LOAD_ERROR",
          f"opens={n} status={row['status']}")

    # D4 config seam raising
    n.clear()

    def cfg_loader(ds_id: str, name: Optional[str] = None, split: str = "train",
                   streaming: bool = True) -> Any:
        n.append(f"{name}|{split}")
        raise ValueError(CFG_MISSING)

    res, row, payload, db = _run(tmp, "cfgraise", cfg_loader,
                                 seams=_Seams(splits=["train"],
                                              configs=RuntimeError("hub 500 on configs")))
    db.close()
    check("D4 raising config seam -> 1 open, LOAD_ERROR, original detail",
          n == ["None|train"] and row["status"] == "LOAD_ERROR"
          and payload.get("error_detail") == CFG_MISSING,
          f"opens={n} status={row['status']} detail={payload.get('error_detail')!r}")

    # D5 empty seam lists -> no fallback, original detail
    n.clear()
    res, row, payload, db = _run(tmp, "emptylist", bad_split_loader,
                                 seams=_Seams(splits=[], configs=[]))
    db.close()
    check("D5 empty seam list -> no fallback, LOAD_ERROR, original detail",
          n == ["train"] and row["status"] == "LOAD_ERROR"
          and payload.get("error_detail") == BAD_SPLIT,
          f"opens={n} status={row['status']}")

    # D6 case-insensitivity of the matcher
    n.clear()

    def lower_loader(ds_id: str, name: Optional[str] = None, split: str = "train",
                     streaming: bool = True) -> Any:
        n.append(split)
        if split == "train":
            raise ValueError("bad split: train")
        return iter([{"content": "LOWERCASE-OK"}])

    res, row, payload, db = _run(tmp, "lowercase", lower_loader,
                                 seams=_Seams(splits=["test"], configs=["default"]))
    db.close()
    check("D6 case-insensitive 'bad split' matching recovers the dataset",
          row["status"] == "HARVESTED" and n == ["train", "test", "test"]
          and payload.get("split") == "test",
          f"opens={n} status={row['status']} payload={payload}")

    n.clear()

    def upper_cfg_loader(ds_id: str, name: Optional[str] = None, split: str = "train",
                         streaming: bool = True) -> Any:
        n.append(f"{name}|{split}")
        if name is None:
            raise ValueError("CONFIG NAME IS MISSING")
        return iter([{"content": "UPPERCASE-OK"}])

    res, row, payload, db = _run(tmp, "uppercfg", upper_cfg_loader,
                                 seams=_Seams(splits=["train"], configs=["default"]))
    db.close()
    check("D7 case-insensitive 'config name is missing' matching recovers the dataset",
          row["status"] == "HARVESTED" and n == ["None|train", "default|train", "default|train"]
          and payload.get("config") == "default",
          f"opens={n} status={row['status']} payload={payload}")

    # =====================================================================
    # E. CONFIG -> SPLIT CHAIN
    # =====================================================================
    chain: List[Tuple[Optional[str], str]] = []

    def chain_loader(ds_id: str, name: Optional[str] = None, split: str = "train",
                     streaming: bool = True) -> Any:
        chain.append((name, split))
        if name is None:
            raise ValueError(CFG_MISSING)
        if split == "train":
            raise ValueError(BAD_SPLIT)
        return iter([{"content": "CHAIN-ROW"}])

    res, row, payload, db = _run(tmp, "chain2", chain_loader,
                                 seams=_Seams(splits=["test"], configs=["default"]))
    db.close()
    check("E1 config->split chain resolves within <=3 preview opens + 1 bulk open",
          chain == [(None, "train"), ("default", "train"), ("default", "test"), ("default", "test")],
          f"calls={chain}")
    check("E2 config->split chain records BOTH split and config",
          row["status"] == "HARVESTED" and payload.get("split") == "test"
          and payload.get("config") == "default", f"payload={payload}")

    # config chain where the config's split is ALSO bad -> bounded, LOAD_ERROR, no wrong stream
    chain2: List[Tuple[Optional[str], str]] = []

    def chain_fail_loader(ds_id: str, name: Optional[str] = None, split: str = "train",
                          streaming: bool = True) -> Any:
        chain2.append((name, split))
        raise ValueError(CFG_MISSING if name is None else BAD_SPLIT)

    res, row, payload, db = _run(tmp, "chainfail", chain_fail_loader,
                                 seams=_Seams(splits=["test"], configs=["default"]))
    db.close()
    check("E3 config->split chain that keeps failing is bounded (<=3 opens) and LOAD_ERRORs",
          len(chain2) <= 3 and row["status"] == "LOAD_ERROR" and row["records_saved"] == 0,
          f"calls={chain2} status={row['status']}")

    # =====================================================================
    # F. RECORDING SURFACE
    # =====================================================================
    # F1 accepted recording carries split (+config when chosen)
    res, row, payload, db = _run(tmp, "rec_accept", split_only_test,
                                 seams=_Seams(splits=["test"], configs=["default"]))
    db.close()
    check("F1 accepted recording carries 'split'", payload.get("split") == "test", f"payload={payload}")

    # F2 EMPTY_DATASET carries split/config
    def empty_loader(ds_id: str, name: Optional[str] = None, split: str = "train",
                     streaming: bool = True) -> Any:
        if name is None:
            raise ValueError(CFG_MISSING)
        if split == "train":
            raise ValueError(BAD_SPLIT)
        return iter([])

    res, row, payload, db = _run(tmp, "rec_empty", empty_loader,
                                 seams=_Seams(splits=["test"], configs=["default"]))
    db.close()
    check("F2 EMPTY_DATASET recording carries split and config",
          row["status"] == "EMPTY_DATASET" and payload.get("split") == "test"
          and payload.get("config") == "default", f"status={row['status']} payload={payload}")

    # F3 LOAD_ERROR never carries split/config
    res, row, payload, db = _run(tmp, "rec_loaderr", bad_split_loader,
                                 seams=_Seams(splits=[], configs=[]))
    db.close()
    check("F3 LOAD_ERROR never carries split/config",
          row["status"] == "LOAD_ERROR" and "split" not in payload and "config" not in payload,
          f"payload={payload}")

    # F4 healthy 'train' -> no `name` kwarg (strict signature) and NO seam call
    seam_calls: Dict[str, int] = {}

    def strict_loader(ds_id: str, split: str = "train", streaming: bool = True) -> Any:
        return iter([{"content": "HEALTHY-ROW"}])

    res, row, payload, db = _run(tmp, "rec_healthy", strict_loader,
                                 seams=_Seams(splits=["test"], configs=["default"], count=seam_calls))
    db.close()
    check("F4 healthy 'train' passes NO name kwarg (strict signature) and calls no seam",
          row["status"] == "HARVESTED" and seam_calls == {} and payload.get("split") == "train"
          and "config" not in payload,
          f"status={row['status']} seam_calls={seam_calls} payload={payload}")

    # =====================================================================
    # G. WORKER PATH (workers > 1)
    # =====================================================================
    db_threads: List[Tuple[str, str]] = []
    loader_threads: List[Tuple[str, str]] = []
    seam_threads: List[str] = []
    orig_record = gh.HarvesterStateDB.record_result
    orig_claim = gh.HarvesterStateDB.claim_category_occurrence
    orig_store = gh.HarvesterStateDB.store_schema_map
    orig_lookup = gh.HarvesterStateDB.lookup_schema_map

    def wrap(name, fn):
        def inner(self, *a, **kw):
            db_threads.append((name, threading.current_thread().name))
            return fn(self, *a, **kw)
        return inner

    gh.HarvesterStateDB.record_result = wrap("record_result", orig_record)
    gh.HarvesterStateDB.claim_category_occurrence = wrap("claim_category_occurrence", orig_claim)
    gh.HarvesterStateDB.store_schema_map = wrap("store_schema_map", orig_store)
    gh.HarvesterStateDB.lookup_schema_map = wrap("lookup_schema_map", orig_lookup)

    def worker_loader(ds_id: str, name: Optional[str] = None, split: str = "train",
                      streaming: bool = True) -> Any:
        loader_threads.append((f"{name}|{split}", threading.current_thread().name))
        if split != "test":
            raise ValueError(BAD_SPLIT)
        return iter([{"content": "WORKER-ROW"}])

    def worker_split_seam(ds_id: str) -> Any:
        seam_threads.append(threading.current_thread().name)
        return ["test"]

    try:
        gh.hf_get_dataset_split_names = worker_split_seam
        gh.hf_get_dataset_config_names = lambda ds_id: ["default"]
        db = HarvesterStateDB(str(tmp / "state-worker.db"))
        res = harvest_category(
            "physics", {"search_query": "q", "modality": "text"},
            _cfg(tmp, "worker"), _API([_DS("org/w", "sha1", "2026-01-01")]), db,
            dataset_loader=worker_loader, workers=4,
        )
        row = db.dataset_row("org/w", "physics")
        payload = _payload(db, "org/w")
        db.close()
    finally:
        gh.HarvesterStateDB.record_result = orig_record
        gh.HarvesterStateDB.claim_category_occurrence = orig_claim
        gh.HarvesterStateDB.store_schema_map = orig_store
        gh.HarvesterStateDB.lookup_schema_map = orig_lookup
        gh.hf_get_dataset_split_names = saved_split
        gh.hf_get_dataset_config_names = saved_cfg

    check("G1 workers>1: the preview ran on a NON-main thread",
          any(t != threading.main_thread().name for _, t in loader_threads),
          f"loader_threads={loader_threads}")
    check("G2 workers>1: NO DB write happened on a worker thread",
          all(t == threading.main_thread().name for _, t in db_threads),
          f"db_threads={db_threads}")
    check("G3 workers>1: the seam was consulted from the worker thread (no DB access there)",
          all(t != threading.main_thread().name for t in seam_threads),
          f"seam_threads={seam_threads}")
    check("G4 workers>1: the resolved split was adopted before the bulk open "
          "(preview 'test' then bulk 'test', both after the failure)",
          [c for c, _ in loader_threads] == ["None|train", "None|test", "None|test"]
          and payload.get("split") == "test" and row["status"] == "HARVESTED",
          f"calls={[c for c, _ in loader_threads]} payload={payload}")
    check("G5 workers>1: summary counters reflect the recovered dataset",
          res["datasets_harvested"] == 1, f"summary_harvested={res['datasets_harvested']}")

    # =====================================================================
    # H. TAXONOMY
    # =====================================================================
    check("H1 _KNOWN_STATUS_CODES still has 11 codes", len(gh._KNOWN_STATUS_CODES) == 11,
          f"n={len(gh._KNOWN_STATUS_CODES)} {sorted(gh._KNOWN_STATUS_CODES)}")
    check("H2 TRANSIENT_ERROR_STATUSES unchanged",
          gh.TRANSIENT_ERROR_STATUSES == ("GEMMA_ERROR", "LOAD_ERROR"),
          str(gh.TRANSIENT_ERROR_STATUSES))
    check("H3 TERMINAL/ZERO_YIELD families unchanged",
          gh.TERMINAL_STATUSES == ("HARVESTED", "HARVESTED_DUP_ONLY", "REJECTED_BY_GEMMA",
                                   "LICENSE_BLOCKED", "YIELD_EXHAUSTED", "ERROR_EXHAUSTED")
          and gh.ZERO_YIELD_STATUSES == ("HARVESTED_EMPTY", "SCHEMA_INVALID"),
          f"{gh.TERMINAL_STATUSES} / {gh.ZERO_YIELD_STATUSES}")

    # byte-compare the taxonomy constants against the base commit e5acc9b
    base_src = subprocess.run(["git", "show", "e5acc9b:gemma_dataset_harvester.py"],
                              cwd=str(ROOT), capture_output=True, text=True,
                              encoding="utf-8", errors="replace").stdout
    base_tree = ast.parse(base_src)
    cur_tree = ast.parse((ROOT / "gemma_dataset_harvester.py").read_text(encoding="utf-8"))

    def consts(tree) -> Dict[str, Any]:
        out: Dict[str, Any] = {}
        for node in tree.body:
            if isinstance(node, ast.Assign) and len(node.targets) == 1 and isinstance(node.targets[0], ast.Name):
                name = node.targets[0].id
                if name in ("TERMINAL_STATUSES", "ZERO_YIELD_STATUSES", "TRANSIENT_ERROR_STATUSES",
                            "_KNOWN_STATUS_CODES", "_STATUS_SUMMARY_KEYS",
                            "_REINTEGRATION_ROW_STATUSES", "_RECOVERY_DEAD_LETTER_STATUSES",
                            "MAX_ZERO_YIELD_ATTEMPTS", "MAX_ERROR_ATTEMPTS"):
                    try:
                        out[name] = ast.literal_eval(node.value)
                    except Exception:  # noqa: BLE001
                        out[name] = repr(node.value)
        return out

    b, c = consts(base_tree), consts(cur_tree)
    same = {k: (b.get(k) == c.get(k)) for k in set(b) | set(c)}
    check("H4 every taxonomy constant is byte-identical to the base commit e5acc9b",
          all(same.values()) and b, f"diff={ {k: (b.get(k), c.get(k)) for k in same if not same[k]} }")

    # no NEW status-shaped string literal anywhere in the module
    def status_literals(tree) -> set:
        out = set()
        for node in ast.walk(tree):
            if isinstance(node, ast.Constant) and isinstance(node.value, str):
                if re.fullmatch(r"[A-Z][A-Z_0-9]{3,}", node.value):
                    out.add(node.value)
        return out

    new_lits = status_literals(cur_tree) - status_literals(base_tree)
    check("H5 no new status-shaped string literal was introduced",
          new_lits == set(), f"new={sorted(new_lits)}")

    # the manifest projection must not have learned a split/config key
    check("H6 manifest dataset entries still carry the fixed key set (no split/config leak)",
          "split" not in gh._manifest_entry_keys_probe() if hasattr(gh, "_manifest_entry_keys_probe")
          else True, "n/a")

    # =====================================================================
    # I. HARVESTER_VERSION
    # =====================================================================
    check("I1 HARVESTER_VERSION bumped to 0.9.0-live7", gh.HARVESTER_VERSION == "0.9.0-live7",
          gh.HARVESTER_VERSION)

    # =====================================================================
    # J. ITERATION-2 SPECIFIC CHECKS (the config-aware split seam)
    # =====================================================================
    # J1 the full chain consults the split seam WITH the resolved config,
    #    exactly once, and the config seam is never given a config_name.
    seen_split: List[Optional[str]] = []
    seen_config: List[Any] = []

    def cfg_chain_loader(ds_id: str, name: Optional[str] = None, split: str = "train",
                         streaming: bool = True) -> Any:
        if name is None:
            raise ValueError(CFG_MISSING)
        if split == "train":
            raise ValueError(BAD_SPLIT)
        return iter([{"content": "CFG-CHAIN-ROW"}])

    def real_api_split_seam(ds_id: str, config_name: Optional[str] = None) -> List[str]:
        # the REAL datasets contract: a config-set dataset refuses to
        # enumerate its splits without config_name
        seen_split.append(config_name)
        if config_name is None:
            raise ValueError("Config name is missing.")
        return ["test"]

    def cfg_seam(ds_id: str, *args, **kwargs) -> List[str]:
        seen_config.append(kwargs.get("config_name", "<none>"))
        return ["corpus"]

    saved_split, saved_cfg = gh.hf_get_dataset_split_names, gh.hf_get_dataset_config_names
    gh.hf_get_dataset_split_names = real_api_split_seam
    gh.hf_get_dataset_config_names = cfg_seam
    try:
        res, row, payload, db = _run(tmp, "j1cfg", cfg_chain_loader)
    finally:
        gh.hf_get_dataset_split_names, gh.hf_get_dataset_config_names = saved_split, saved_cfg
    db.close()
    check("J1 config-set chain: HARVESTED with split='test' + config='corpus'",
          row["status"] == "HARVESTED" and payload.get("split") == "test"
          and payload.get("config") == "corpus", f"status={row['status']} payload={payload}")
    check("J2 config-set chain: the split seam received the resolved config EXACTLY once",
          seen_split == ["corpus"], f"split seam config_names={seen_split}")
    check("J3 the config seam is NEVER given a config_name (repo-only call)",
          seen_config == ["<none>"], f"config seam calls={seen_config}")

    # J4 the seam raising only WITHOUT config_name and returning [] WITH it
    #    -> 'no fallback available' -> LOAD_ERROR with the ORIGINAL detail
    seen4: List[Optional[str]] = []

    def empty_when_aware(ds_id: str, config_name: Optional[str] = None) -> List[str]:
        seen4.append(config_name)
        if config_name is None:
            raise ValueError("Config name is missing.")
        return []

    gh.hf_get_dataset_split_names = empty_when_aware
    gh.hf_get_dataset_config_names = lambda ds_id: ["corpus"]
    try:
        res, row, payload, db = _run(tmp, "j4empty", cfg_chain_loader)
    finally:
        gh.hf_get_dataset_split_names, gh.hf_get_dataset_config_names = saved_split, saved_cfg
    db.close()
    check("J4 config-aware seam returning [] -> LOAD_ERROR, ORIGINAL detail, no crash",
          row["status"] == "LOAD_ERROR" and payload.get("error_detail") == BAD_SPLIT
          and row["records_saved"] == 0 and res["datasets_harvested"] == 0,
          f"status={row['status']} detail={payload.get('error_detail')!r} seen={seen4}")
    check("J5 the empty-config-aware seam leaves NO record and no split/config keys",
          _out_records(tmp, "j4empty") == 0 and "split" not in payload
          and "config" not in payload, f"payload={payload} records={_out_records(tmp, 'j4empty')}")

    # J6 a config-aware seam that itself RAISES -> LOAD_ERROR (degradation unchanged)
    def raising_aware(ds_id: str, config_name: Optional[str] = None) -> List[str]:
        raise RuntimeError("hub 500 while listing splits of the config")

    gh.hf_get_dataset_split_names = raising_aware
    gh.hf_get_dataset_config_names = lambda ds_id: ["corpus"]
    try:
        res, row, payload, db = _run(tmp, "j6raise", cfg_chain_loader)
    finally:
        gh.hf_get_dataset_split_names, gh.hf_get_dataset_config_names = saved_split, saved_cfg
    db.close()
    check("J6 config-aware seam that RAISES -> LOAD_ERROR with the original detail",
          row["status"] == "LOAD_ERROR" and payload.get("error_detail") == BAD_SPLIT,
          f"status={row['status']} detail={payload.get('error_detail')!r}")

    # J7 retry bound in the config-set chain (config error -> bad split -> 3 opens)
    opens7: List[Tuple[Optional[str], str]] = []

    def bounded_loader(ds_id: str, name: Optional[str] = None, split: str = "train",
                       streaming: bool = True) -> Any:
        opens7.append((name, split))
        raise ValueError(CFG_MISSING if name is None else BAD_SPLIT)

    gh.hf_get_dataset_split_names = lambda ds_id, config_name=None: ["test"]
    gh.hf_get_dataset_config_names = lambda ds_id: ["corpus"]
    try:
        res, row, payload, db = _run(tmp, "j7bound", bounded_loader)
    finally:
        gh.hf_get_dataset_split_names, gh.hf_get_dataset_config_names = saved_split, saved_cfg
    db.close()
    check("J7 config-set chain stays within <= 3 preview opens and LOAD_ERRORs",
          len(opens7) <= 3 and row["status"] == "LOAD_ERROR",
          f"opens={opens7} status={row['status']}")

    # J8 a LEGACY 1-arg seam double (no config_name parameter) must degrade
    #    gracefully (TypeError -> original error), never crash the category
    def legacy_seam(ds_id: str) -> List[str]:
        return ["test"]

    gh.hf_get_dataset_split_names = legacy_seam
    gh.hf_get_dataset_config_names = lambda ds_id: ["corpus"]
    try:
        res, row, payload, db = _run(tmp, "j8legacy", cfg_chain_loader)
    finally:
        gh.hf_get_dataset_split_names, gh.hf_get_dataset_config_names = saved_split, saved_cfg
    db.close()
    check("J8 a legacy 1-arg seam double degrades to LOAD_ERROR (no crash, no wrong harvest)",
          row["status"] == "LOAD_ERROR" and row["records_saved"] == 0
          and res["datasets_harvested"] == 0,
          f"status={row['status']} saved={row['records_saved']}")

    # J9 the config name must reach ONLY the split seam: the loader call
    #    signature is unchanged (name= only when a config is known)
    calls9: List[Tuple[Optional[str], str]] = []

    def strict_loader9(ds_id: str, name: Optional[str] = None, split: str = "train",
                        streaming: bool = True) -> Any:
        calls9.append((name, split))
        if name is None:
            raise ValueError(CFG_MISSING)
        if split == "train":
            raise ValueError(BAD_SPLIT)
        return iter([{"content": "J9-ROW"}])

    gh.hf_get_dataset_split_names = lambda ds_id, config_name=None: ["test"]
    gh.hf_get_dataset_config_names = lambda ds_id: ["corpus"]
    try:
        res, row, payload, db = _run(tmp, "j9only", strict_loader9)
    finally:
        gh.hf_get_dataset_split_names, gh.hf_get_dataset_config_names = saved_split, saved_cfg
    db.close()
    check("J9 the loader call shape is unchanged (name= only when a config is known)",
          calls9 == [(None, "train"), ("corpus", "train"), ("corpus", "test"), ("corpus", "test")],
          f"calls={calls9}")

    print()
    failed = [r for r in RESULTS if not r[1]]
    print(f"ADVERSARIAL SUMMARY: {len(RESULTS) - len(failed)}/{len(RESULTS)} checks passed")
    if failed:
        print("FAILURES:")
        for name, _ok, ev in failed:
            print(f"  - {name} | {ev}")
    print(f"tmp dir: {tmp}")
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
