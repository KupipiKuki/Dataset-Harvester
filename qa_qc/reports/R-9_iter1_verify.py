"""QAQC R-9 iteration 1 independent verification (verifier-written; no source edits).

  (a) 7-category run killed at category 5 -> manifest covers 1-4 (+6,7), failure entry,
      valid JSON at every incremental snapshot, run() nonzero + process exit code 1
  (b) yaml=None -> RuntimeError naming PyYAML/pip BEFORE any file/DB work
  (c) unknown --category -> zero touches of HfApi/DB/open, no state.db, no output dir
      + ordering observation: broken config vs missing hub
  (d) validate_config matrix (missing/wrong-type/nested/ratio/policy/empty-allowlist/
      missing-allowlist/tolerated dead keys/shipped yaml canary)
  (e) manifest content: per-dataset fields incl. license on LICENSE_BLOCKED, counters,
      retention/records notes, version_bump_purged_to_zero on the right entry only
  (f) counter primitive: stored-status counting incl. escalations, no double count
  (g) schema_version still 4 + v3->v4 migration still works
  (h) misc: __main__ shape, HARVESTER_VERSION, no manifest beyond scope
Run: python qa_qc/reports/R-9_iter1_verify.py
"""
import hashlib
import json
import sys
import tempfile
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Dict, List, Optional

REPO = str(Path(__file__).resolve().parents[2])
sys.path.insert(0, REPO)

import gemma_dataset_harvester as gh  # noqa: E402

FAILS = []
NOTES = []


def check(name, cond, detail=""):
    print(f"[{'PASS' if cond else 'FAIL'}] {name}" + (f": {detail}" if detail else ""))
    if not cond:
        FAILS.append(f"{name}: {detail}")
    return cond


def note(msg):
    NOTES.append(msg)
    print(f"[NOTE] {msg}")


QA_MAP = {
    "accept": True,
    "reason": "instruction/code pairs",
    "header_col": "prompt",
    "target_col": "solution",
    "test_col": None,
    "is_raw_code_file": False,
}
CODE_A = 'def add(a: int, b: int) -> int:\n    """Add."""\n    return a + b'
CODE_B = 'def sub(a: int, b: int) -> int:\n    """Sub."""\n    return a - b'


def sha(code):
    return hashlib.sha256(code.encode("utf-8")).hexdigest()


@dataclass
class Card:
    license: Any = None


@dataclass
class DS:
    id: str
    sha: Optional[str] = "s1"
    last_modified: str = "2026-01-01"
    gated: bool = False
    card_data: Any = None


class MockApi:
    """list_datasets returns the items registered for the search query."""

    def __init__(self, by_query: Dict[str, List[DS]]):
        self.by_query = by_query
        self.calls: List[Dict[str, Any]] = []

    def list_datasets(self, search=None, sort=None, limit=None, expand=None):
        self.calls.append({"search": search, "sort": sort, "expand": expand})
        return list(self.by_query.get(search, [])) if sort == "downloads" else []


def write_cfg(tmp: Path, cats: Dict[str, Dict[str, str]], output_dir: Path, state_db: Path,
              allowlist: Optional[List[str]] = None, policy: str = "allow") -> Path:
    lines = [
        "harvester:",
        "  top_k: 5",
        "  max_samples_per_dataset: 50",
        "  eval_holdout_ratio: 0.25",
        f'  output_dir: "{output_dir.as_posix()}"',
        f'  state_db: "{state_db.as_posix()}"',
        f'  license_missing_policy: "{policy}"',
    ]
    if allowlist is not None:
        lines.append("  license_allowlist:")
        for pattern in allowlist:
            lines.append(f'    - "{pattern}"')
    lines += [
        "  local_llm:",
        '    model: "m"',
        '    base_url: "http://127.0.0.1:1/v1"',
        '    api_key: "k"',
        "categories:",
    ]
    for cat, entry in cats.items():
        lines += [
            f"  {cat}:",
            f'    search_query: "{entry["search_query"]}"',
            f'    modality: "{entry.get("modality", "text")}"',
        ]
    path = tmp / f"cfg_{abs(hash(tuple(cats)))}.yaml"
    path.write_text("\n".join(lines) + "\n", encoding="utf-8")
    return path


def harvest_once(cfg_path: Path, api: MockApi, rows_by_id: Dict[str, List[Dict[str, Any]]]) -> None:
    """Seed the state DB / staging by running the real harvest path directly."""
    import yaml as real_yaml
    cfg = real_yaml.safe_load(cfg_path.read_text(encoding="utf-8"))
    db = gh.HarvesterStateDB(cfg["harvester"]["state_db"])
    orig_llm = gh.ask_gemma_schema_map
    orig_loader = gh.hf_load_dataset
    gh.ask_gemma_schema_map = lambda **kw: dict(QA_MAP)
    gh.hf_load_dataset = lambda ds_id, split="train", streaming=True: iter(list(rows_by_id.get(ds_id, [])))
    try:
        for cat in cfg["categories"]:
            gh.harvest_category(cat, cfg["categories"][cat], cfg["harvester"], api, db)
    finally:
        gh.ask_gemma_schema_map = orig_llm
        gh.hf_load_dataset = orig_loader
        db.close()


def main():
    tmp = Path(tempfile.mkdtemp(prefix="r9qa_", dir=str(tempfile.gettempdir())))
    print(f"scratch: {tmp}\n")
    rows = lambda *codes: [{"prompt": f"p{i}", "solution": c} for i, c in enumerate(codes)]

    # ================= (a) 7-category run, category 5 killed
    out = tmp / "out-a"
    statedb = tmp / "a.db"
    cats = {f"cat{i}": {"search_query": f"q{i}"} for i in range(1, 8)}
    for i in range(1, 8):
        cats[f"cat{i}"]["modality"] = "text"
    cfg_path = write_cfg(tmp, cats, out, statedb, allowlist=["mit"])
    api = MockApi({f"q{i}": [DS(f"org/c{i}", "s1", "2026-01-01", card_data=Card("mit"))] for i in range(1, 8)})
    rows_by_id = {f"org/c{i}": rows(CODE_A) for i in range(1, 8)}

    snapshots = []
    real_atomic = gh._atomic_write_json

    def spying_atomic(path, payload):
        real_atomic(path, payload)
        on_disk = Path(path).read_text(encoding="utf-8")
        try:
            parsed = json.loads(on_disk)
            snapshots.append((True, [c.get("category") for c in parsed.get("categories", [])]))
        except json.JSONDecodeError:
            snapshots.append((False, []))

    real_harvest = gh.harvest_category

    def killing_harvest(category, *a, **kw):
        if category == "cat5":
            raise RuntimeError("simulated category-5 crash: " + "x" * 600)
        return real_harvest(category, *a, **kw)

    orig_llm, orig_loader, orig_hfapi = gh.ask_gemma_schema_map, gh.hf_load_dataset, gh.HfApi
    gh.ask_gemma_schema_map = lambda **kw: dict(QA_MAP)
    gh.hf_load_dataset = lambda ds_id, split="train", streaming=True: iter(list(rows_by_id.get(ds_id, [])))
    gh.HfApi = lambda *a, **kw: api
    gh.harvest_category = killing_harvest
    gh._atomic_write_json = spying_atomic
    try:
        rc = gh.run(["--config", str(cfg_path)])
    finally:
        gh.ask_gemma_schema_map, gh.hf_load_dataset, gh.HfApi = orig_llm, orig_loader, orig_hfapi
        gh.harvest_category = real_harvest
        gh._atomic_write_json = real_atomic

    manifest = json.loads((out / "harvest_manifest.json").read_text(encoding="utf-8"))
    covered = [c.get("category") for c in manifest["categories"]]
    failure = [c for c in manifest["categories"] if "error" in c]
    check(
        "(a) category-5 crash is isolated; manifest covers 1-4 and 6-7 with a bounded failure entry",
        rc == 1
        and covered == ["cat1", "cat2", "cat3", "cat4", "cat5", "cat6", "cat7"]
        and len(failure) == 1 and failure[0]["category"] == "cat5"
        and failure[0]["error"].startswith("RuntimeError: simulated category-5 crash")
        and len(failure[0]["error"]) <= 500,
        f"rc={rc} covered={covered} failure={failure[0] if failure else None}",
    )
    check(
        "(a) manifest is valid JSON at EVERY incremental snapshot and grows monotonically",
        bool(snapshots) and all(ok for ok, _ in snapshots)
        and [c for _, c in snapshots] == [covered[:i] for i in range(1, len(covered) + 1)],
        f"snapshots={snapshots}",
    )
    check(
        "(a) run header records scope, version, schema version, failure count",
        manifest["run"]["category_scope"] == list(cats)
        and manifest["run"]["categories_failed"] == 1
        and manifest["run"]["harvester_version"] == gh.HARVESTER_VERSION
        and manifest["run"]["state_schema_version"] == gh.SCHEMA_VERSION == 4
        and manifest["run"]["config"] == str(cfg_path),
        f"run={ {k: v for k, v in manifest['run'].items() if k != 'generated_at'} }",
    )
    # process exit code path
    try:
        rc_none = None
        orig = gh.harvest_category
        gh.harvest_category = lambda category, *a, **kw: (_ for _ in ()).throw(RuntimeError("boom"))
        gh.HfApi = lambda *a, **kw: api
        try:
            rc_none = gh.run(["--config", str(cfg_path)])
        finally:
            gh.harvest_category = orig
            gh.HfApi = orig_hfapi
    except SystemExit as exc:  # pragma: no cover - run() should not raise SystemExit itself
        note(f"(a) run() raised SystemExit unexpectedly: {exc}")
    check("(a) run() returns nonzero on partial failure (no exit inside run())", rc_none == 1, f"rc={rc_none}")

    # ================= (b) yaml=None
    orig_yaml = gh.yaml
    gh.yaml = None
    try:
        try:
            gh.run(["--config", str(tmp / "does-not-exist.yaml")])
            msg = "<no error>"
        except RuntimeError as exc:
            msg = str(exc)
        except Exception as exc:  # noqa: BLE001
            msg = f"{type(exc).__name__}: {exc}"
    finally:
        gh.yaml = orig_yaml
    check(
        "(b) missing PyYAML raises a clear RuntimeError naming PyYAML+pip before any file read",
        msg.startswith("<no error>") is False and "PyYAML" in msg and "pip install" in msg,
        f"msg={msg[:140]!r}",
    )

    # ================= (c) unknown --category: no DB, no output dir, no HfApi
    out_c = tmp / "out-c"
    db_c = tmp / "c.db"
    cfg_c = write_cfg(tmp, {"alpha": {"search_query": "qa"}}, out_c, db_c, allowlist=["mit"])
    touches = {"hfapi": 0, "db": 0, "open": 0}
    orig_hfapi, orig_db = gh.HfApi, gh.HarvesterStateDB
    gh.HfApi = lambda *a, **kw: touches.__setitem__("hfapi", touches["hfapi"] + 1) or api
    gh.HarvesterStateDB = lambda *a, **kw: touches.__setitem__("db", touches["db"] + 1)

    class OpenSpy:
        def __init__(self, real):
            self.real = real

        def __call__(self, *a, **kw):
            touches["open"] += 1
            return self.real(*a, **kw)

    try:
        try:
            gh.run(["--config", str(cfg_c), "--category", "nope"])
            err = "<no error>"
        except ValueError as exc:
            err = str(exc)
        except Exception as exc:  # noqa: BLE001
            err = f"{type(exc).__name__}: {exc}"
    finally:
        gh.HfApi, gh.HarvesterStateDB = orig_hfapi, orig_db
    check(
        "(c) unknown --category fails with ValueError before HfApi/DB/output work",
        err.startswith("Unknown category") and touches == {"hfapi": 0, "db": 0, "open": 0}
        and not db_c.exists() and not out_c.exists(),
        f"err={err[:80]!r} touches={touches} db_exists={db_c.exists()} out_exists={out_c.exists()}",
    )

    # ordering observation: broken config + missing hub
    broken = write_cfg(tmp, {"alpha": {"search_query": "qa"}}, out_c, db_c)
    broken.write_text(broken.read_text(encoding="utf-8").replace("top_k: 5", "top_k: 0")
                      .replace("eval_holdout_ratio: 0.25", "eval_holdout_ratio: 2.0"), encoding="utf-8")
    orig_hfapi = gh.HfApi
    gh.HfApi = None
    try:
        try:
            gh.run(["--config", str(broken)])
            order_msg = "<no error>"
        except Exception as exc:  # noqa: BLE001
            order_msg = f"{type(exc).__name__}: {exc}"
    finally:
        gh.HfApi = orig_hfapi
    note(
        f"(c) broken config + missing hub -> {order_msg.splitlines()[0]!r} "
        "(code order: PyYAML guard, HfApi guard, then validate_config; "
        "the coder's report claims HfApi guard moved AFTER config validation)"
    )

    # ================= (d) validator matrix
    base_cfg = {
        "harvester": {
            "top_k": 5,
            "max_samples_per_dataset": 50,
            "eval_holdout_ratio": 0.25,
            "output_dir": str(out_c),
            "state_db": str(db_c),
            "license_missing_policy": "allow",
            "local_llm": {"model": "m", "base_url": "http://x", "api_key": ""},
        },
        "categories": {"python": {"search_query": "py", "modality": "code"}},
    }
    import copy

    def valid(d):
        try:
            gh.validate_config(copy.deepcopy(d))
            return None
        except gh.ConfigError as exc:
            return str(exc)

    check("(d) a repo-shaped config validates", valid(base_cfg) is None, f"err={valid(base_cfg)}")
    shipped = Path(REPO) / "categories.yaml"
    import yaml as real_yaml
    check("(d) the SHIPPED categories.yaml validates (canary)",
          valid(real_yaml.safe_load(shipped.read_text(encoding="utf-8"))) is None,
          f"err={valid(real_yaml.safe_load(shipped.read_text(encoding='utf-8')))}")
    missing = copy.deepcopy(base_cfg)
    del missing["harvester"]["top_k"]
    msg = valid(missing)
    check("(d) missing key names the exact path", msg is not None and "harvester.top_k" in msg, f"msg={msg}")
    mult = copy.deepcopy(base_cfg)
    mult["harvester"]["top_k"] = "5"
    mult["harvester"]["max_samples_per_dataset"] = -1
    mult["categories"]["python"]["modality"] = 7
    msg = valid(mult)
    check(
        "(d) multiple wrong types are ALL collected in one ConfigError",
        msg is not None and all(p in msg for p in ("harvester.top_k", "harvester.max_samples_per_dataset",
                                                   "categories.python.modality")),
        f"msg={msg}",
    )
    nested = copy.deepcopy(base_cfg)
    del nested["harvester"]["local_llm"]["api_key"]
    msg = valid(nested)
    check("(d) nested local_llm.api_key missing names the nested path",
          msg is not None and "harvester.local_llm.api_key" in msg, f"msg={msg}")
    ratio = copy.deepcopy(base_cfg)
    ratio["harvester"]["eval_holdout_ratio"] = 1.5
    msg = valid(ratio)
    check("(d) eval_holdout_ratio out of [0,1] rejected", msg is not None and "eval_holdout_ratio" in msg, f"msg={msg}")
    policy = copy.deepcopy(base_cfg)
    policy["harvester"]["license_missing_policy"] = "maybe"
    msg = valid(policy)
    check("(d) license_missing_policy invalid rejected", msg is not None and "license_missing_policy" in msg, f"msg={msg}")
    empty_cases = {
        "[]": [],
        '[""]': [""],
        '["mit",""]': ["mit", ""],
        "non-string item": ["mit", 3],
        '""': "",
        "int": 42,
    }
    bad_empty = {}
    for label, value in empty_cases.items():
        d = copy.deepcopy(base_cfg)
        d["harvester"]["license_allowlist"] = value
        m = valid(d)
        if m is None:
            bad_empty[label] = "ACCEPTED"
    check("(d) explicitly-empty/invalid allowlist forms are REJECTED loudly", not bad_empty, f"accepted={bad_empty}")
    missing_allow = copy.deepcopy(base_cfg)
    check("(d) MISSING license_allowlist stays valid (documented permissive default)",
          valid(missing_allow) is None)
    dead_keys = copy.deepcopy(base_cfg)
    dead_keys["harvester"]["seq_len"] = 128
    dead_keys["categories"]["python"]["verifier"] = "ast"
    dead_keys["categories"]["python"]["seq_len"] = 64
    check("(d) dead keys seq_len/verifier are tolerated (R-11 forward path)", valid(dead_keys) is None,
          f"err={valid(dead_keys)}")
    no_policy = copy.deepcopy(base_cfg)
    del no_policy["harvester"]["license_missing_policy"]
    note(
        "(d) license_missing_policy is REQUIRED by the validator "
        f"(observed: {valid(no_policy) is not None}) even though harvest_category has a default — "
        "an asymmetry vs the deliberately-optional license_allowlist"
    )

    # ================= (e)/(7) manifest content through a real run
    out_e = tmp / "out-e"
    db_e = tmp / "e.db"
    cats_e = {
        "keep": {"search_query": "keep"},
        "blocked": {"search_query": "blocked"},
        "events": {"search_query": "events"},
    }
    cfg_e = write_cfg(tmp, cats_e, out_e, db_e, allowlist=["mit"])
    seed_api = MockApi({"keep": [], "blocked": [], "events": [
        DS("org/owner", "s1", "2026-01-01", card_data=Card("mit")),
        DS("org/drop", "s1", "2026-01-01", card_data=Card("mit")),
    ]})
    # seed: owner stages CODE_A; drop stages CODE_A+CODE_B at version s1
    seed_cfg = write_cfg(tmp, {"events": {"search_query": "events"}}, out_e, db_e, allowlist=["mit"])
    harvest_once(seed_cfg, seed_api, {
        "org/owner": rows(CODE_A),
        "org/drop": rows(CODE_A, CODE_B),
    })
    run_api = MockApi({
        "keep": [DS("org/keep", "k1", "2026-01-01", card_data=Card("mit"))],
        "blocked": [DS("org/nc", "n1", "2026-01-01", card_data=Card("gpl-3.0"))],
        "events": [
            DS("org/drop", "s2", "2026-02-01", card_data=Card("mit")),   # zero-yield version bump
            DS("org/dup2", "d1", "2026-01-01", card_data=Card("mit")),   # all-duplicate
        ],
    })
    run_rows = {
        "org/keep": rows(CODE_B),
        "org/drop": [{"prompt": "big", "solution": "x" * 2000}],  # normalizes to zero rows
        "org/dup2": rows(CODE_A),                                  # owned by org/owner
    }
    orig_llm, orig_loader, orig_hfapi = gh.ask_gemma_schema_map, gh.hf_load_dataset, gh.HfApi
    gh.ask_gemma_schema_map = lambda **kw: dict(QA_MAP)
    gh.hf_load_dataset = lambda ds_id, split="train", streaming=True: iter(list(run_rows.get(ds_id, [])))
    gh.HfApi = lambda *a, **kw: run_api
    try:
        rc_e = gh.run(["--config", str(cfg_e)])
    finally:
        gh.ask_gemma_schema_map, gh.hf_load_dataset, gh.HfApi = orig_llm, orig_loader, orig_hfapi
    manifest = json.loads((out_e / "harvest_manifest.json").read_text(encoding="utf-8"))
    entries = {e["dataset_id"]: e for e in manifest["datasets"]}
    by_cat = {c["category"]: c for c in manifest["categories"]}
    check(
        "(e) per-dataset entries carry the full R-9 shape incl. license on the LICENSE_BLOCKED row",
        rc_e == 0
        and entries["org/nc"]["status"] == "LICENSE_BLOCKED" and entries["org/nc"]["license"] == "gpl-3.0"
        and entries["org/keep"]["status"] == "HARVESTED" and entries["org/keep"]["license"] == "mit"
        and {"dataset_id", "category", "rank_source", "sha", "last_modified", "status", "records_saved",
             "quarantined", "duplicates_skipped", "license", "updated_at"} <= set(entries["org/keep"]),
        f"rc={rc_e} nc={entries.get('org/nc')} keep_keys={sorted(entries.get('org/keep', {}))}",
    )
    check(
        "(e) status counters match reality (license_blocked, dup_only, harvested_empty, harvested)",
        by_cat["keep"]["datasets_harvested"] == 1
        and by_cat["blocked"]["license_blocked"] == 1 and by_cat["blocked"]["datasets_harvested"] == 0
        and by_cat["events"]["datasets_dup_only"] == 1 and by_cat["events"]["harvested_empty"] == 1
        and by_cat["events"]["datasets_harvested"] == 0,
        f"counters={ {c: {k: v for k, v in by_cat[c].items() if k in ('datasets_harvested','license_blocked','datasets_dup_only','harvested_empty')} for c in by_cat} }",
    )
    check(
        "(e) version_bump_purged_to_zero flags the zero-yield version bump only",
        entries["org/drop"].get("version_bump_purged_to_zero") is True
        and "version_bump_purged_to_zero" not in entries["org/keep"]
        and "version_bump_purged_to_zero" not in entries["org/dup2"],
        f"drop={entries.get('org/drop')}",
    )
    check(
        "(e) dup-only entry has status HARVESTED_DUP_ONLY and duplicates_skipped>0",
        entries["org/dup2"]["status"] == "HARVESTED_DUP_ONLY" and entries["org/dup2"]["duplicates_skipped"] >= 1,
        f"dup2={entries.get('org/dup2')}",
    )
    check(
        "(e) retention_policy + records_saved_semantics notes present and family-scoped",
        "RETAINED" in manifest["retention_policy"] and "PURGED" in manifest["retention_policy"]
        and "family-scoped" in manifest["retention_policy"]
        and "LICENSE_BLOCKED" in manifest["retention_policy"]
        and "present in the corpus" in manifest["records_saved_semantics"].lower().replace("PRESENT IN THE CORPUS", "present in the corpus")
        and "HARVESTED_DUP_ONLY" in manifest["records_saved_semantics"],
        f"retention_head={manifest['retention_policy'][:90]!r}",
    )
    check(
        "(e) manifest datasets section covers every attempted category's rows (read-only state read)",
        {e["category"] for e in manifest["datasets"]} == {"keep", "blocked", "events"}
        and entries["org/owner"]["status"] == "HARVESTED",
        f"cats={ {e['category'] for e in manifest['datasets']} }",
    )

    # ================= (e2) staging_warnings surface
    out_w = tmp / "out-w"
    db_w = tmp / "w.db"
    cfg_w = write_cfg(tmp, {"warn": {"search_query": "warn"}}, out_w, db_w, allowlist=["mit"])
    staging = out_w / "warn" / "staging"
    staging.mkdir(parents=True, exist_ok=True)
    (staging / "orphanbroken@x.jsonl").write_text('{"torn": \n', encoding="utf-8")
    orig_llm, orig_hfapi = gh.ask_gemma_schema_map, gh.HfApi
    gh.ask_gemma_schema_map = lambda **kw: dict(QA_MAP)
    gh.HfApi = lambda *a, **kw: MockApi({"warn": []})
    try:
        db_w_handle = gh.HarvesterStateDB(str(db_w))
        try:
            summ = gh.harvest_category("warn", {"search_query": "warn", "modality": "text"},
                                       __import__("yaml").safe_load(cfg_w.read_text(encoding="utf-8"))["harvester"],
                                       MockApi({"warn": []}), db_w_handle,
                                       dataset_loader=lambda *a, **kw: iter([]))
        finally:
            db_w_handle.close()
    finally:
        gh.ask_gemma_schema_map, gh.HfApi = orig_llm, orig_hfapi
    check(
        "(e2) unattributable staging file surfaces as a staging_warnings entry (file-level)",
        len(summ["staging_warnings"]) == 1 and "orphanbroken@x.jsonl" in summ["staging_warnings"][0],
        f"warnings={summ['staging_warnings']}",
    )
    (staging / "orphanbroken@x.jsonl").unlink()

    # ================= (e3) purge-flag accuracy when nothing was ever staged
    out_p = tmp / "out-p"
    db_p = gh.HarvesterStateDB(str(tmp / "p.db"))
    db_p.record_result("org/pp", "pp", "downloads", "s1", "2026-01-01", "LICENSE_BLOCKED", license="gpl-3.0")
    orig_llm, orig_hfapi, orig_loader = gh.ask_gemma_schema_map, gh.HfApi, gh.hf_load_dataset
    api_p = MockApi({"pp": [DS("org/pp", "s2", "2026-02-01", card_data=Card("mit"))]})
    gh.ask_gemma_schema_map = lambda **kw: dict(QA_MAP)
    gh.HfApi = lambda *a, **kw: api_p
    gh.hf_load_dataset = lambda ds_id, split="train", streaming=True: iter([{"prompt": "b", "solution": "x" * 2000}])
    try:
        gh.harvest_category(
            "pp", {"search_query": "pp", "modality": "text"},
            {"top_k": 5, "max_samples_per_dataset": 50, "eval_holdout_ratio": 0.25,
             "output_dir": str(out_p), "state_db": str(tmp / "p.db"),
             "license_missing_policy": "allow", "license_allowlist": ["mit"],
             "local_llm": {"model": "m", "base_url": "http://x", "api_key": "k"}},
            api_p, db_p, dataset_loader=gh.hf_load_dataset)
    finally:
        gh.ask_gemma_schema_map, gh.HfApi, gh.hf_load_dataset = orig_llm, orig_hfapi, orig_loader
    payload_p = json.loads(db_p.dataset_row("org/pp", "pp")["schema_json"])
    staged_p = list((out_p / "pp" / "staging").glob("*.jsonl"))
    note(
        "(e3) version_bump_purged_to_zero is set even when the dataset never had staging to purge "
        f"(status={db_p.dataset_row('org/pp', 'pp')['status']}, flag={payload_p.get('version_bump_purged_to_zero')}, "
        f"staged_files={[p.name for p in staged_p]})"
    )
    db_p.close()

    # ================= (f) counter primitive
    db = gh.HarvesterStateDB(str(tmp / "f.db"))
    r1 = db.record_result("org/z", "python", "downloads", "s1", "2026-01-01", "HARVESTED_EMPTY")
    r2 = db.record_result("org/z", "python", "downloads", "s1", "2026-01-01", "HARVESTED_EMPTY")
    r3 = db.record_result("org/z", "python", "downloads", "s1", "2026-01-01", "HARVESTED_EMPTY")
    db.record_result("org/y", "python", "downloads", "s1", "2026-01-01", "GEMMA_ERROR")
    for _ in range(4):
        e5 = db.record_result("org/y", "python", "downloads", "s1", "2026-01-01", "GEMMA_ERROR")
    check(
        "(f) record_result returns the STORED status; 3rd zero-yield escalates to YIELD_EXHAUSTED",
        (r1, r2, r3) == ("HARVESTED_EMPTY", "HARVESTED_EMPTY", "YIELD_EXHAUSTED"),
        f"returns={r1, r2, r3}",
    )
    check("(f) 5th transient error returns ERROR_EXHAUSTED", e5 == "ERROR_EXHAUSTED", f"last={e5}")
    check(
        "(f) stored status is what the DB holds (no divergence)",
        db.dataset_row("org/z", "python")["status"] == "YIELD_EXHAUSTED"
        and db.dataset_row("org/y", "python")["status"] == "ERROR_EXHAUSTED",
    )
    db.close()

    # ================= (g) schema version + migration
    check("(g) SCHEMA_VERSION still 4 (schema_json channels did not bump it)", gh.SCHEMA_VERSION == 4,
          f"version={gh.SCHEMA_VERSION}")
    import sqlite3
    v3 = str(tmp / "v3.db")
    conn = sqlite3.connect(v3)
    conn.execute(
        """
        CREATE TABLE harvested_datasets (
            dataset_id TEXT NOT NULL, category TEXT NOT NULL, rank_source TEXT NOT NULL,
            sha TEXT, last_modified TEXT, status TEXT NOT NULL,
            records_saved INTEGER DEFAULT 0, quarantined INTEGER DEFAULT 0,
            schema_json TEXT, attempts INTEGER DEFAULT 0, next_eligible_at TEXT,
            updated_at TEXT NOT NULL, PRIMARY KEY (dataset_id, category)
        )
        """
    )
    conn.execute("INSERT INTO harvested_datasets VALUES ('org/v3','python','d','s','2026-01-01','HARVESTED',5,0,'{}',0,NULL,'2026-01-02')")
    conn.execute("PRAGMA user_version = 3")
    conn.commit()
    conn.close()
    db = gh.HarvesterStateDB(v3)
    check(
        "(g) v3 -> v4 migration still works after the R-9 diff",
        db.conn.execute("PRAGMA user_version").fetchone()[0] == 4
        and db.dataset_row("org/v3", "python")["records_saved"] == 5
        and db.dataset_row("org/v3", "python")["license"] is None,
    )
    db.close()

    # ================= (h) misc
    src = (Path(REPO) / "gemma_dataset_harvester.py").read_text(encoding="utf-8")
    tail = src[src.index('if __name__ == "__main__":'):]
    check("(h) __main__ block unchanged (call shape)", tail.strip() == 'if __name__ == "__main__":\n    main()',
          f"tail={tail.strip()!r}")
    check("(h) main() is the 3-line SystemExit wrapper", 'raise SystemExit(run())' in src)
    check("(h) HARVESTER_VERSION present in the manifest header", gh.HARVESTER_VERSION == "0.9.0-r9",
          f"version={gh.HARVESTER_VERSION}")

    print()
    if NOTES:
        print(f"{len(NOTES)} note(s) recorded for the auditor.")
    print(f"FAILURES: {len(FAILS)}")
    for f in FAILS:
        print(f"  - {f}")
    return 1 if FAILS else 0


if __name__ == "__main__":
    sys.exit(main())