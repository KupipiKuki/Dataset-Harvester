"""QAQC R-8 iteration 1 independent verification (verifier-written; no source edits).

  (a) pre-LLM/pre-stream gate with own spies (0 LLM calls, 0 loader calls), license column set
  (b) allowed license proceeds -> HARVESTED + license persisted
  (c) matching matrix beyond the coder's (case, whitespace, wildcards, multi-license all-parts)
  (d) missing license under allow (warning marker) and block (pre-stream block, NULL license)
  (e) expand composition + TypeError fallback at binding level and end-to-end
  (f) LICENSE_BLOCKED version stability (same version skip, sha change re-enables)
  (g) attempts/streak behaviour (0 attempts, NULL timer, streak RESET observed)
  (h) migrations: real v3 DB -> v4 (data intact, idempotent), pre-R-3 -> v4
  (i) LICENSE_BLOCKED never purges staging (decoy + old-version staging survive)
  (j) fail-open allowlist coercion edges
  (k) bounded status + bounded reason with a 600-char license
  (l) license threaded to every recording family (spot: 6 paths)
  (m) manifest surface: check what harvest_manifest.json actually contains
Run: python qa_qc/reports/R-8_iter1_verify.py
"""
import hashlib
import json
import sqlite3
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
STALE = "def legacy(df):\n    return list(df.iteritems())"


def sha(code):
    return hashlib.sha256(code.encode("utf-8")).hexdigest()


@dataclass
class Card:
    license: Any = None


@dataclass
class DS:
    id: str
    sha: Optional[str] = "sha1"
    last_modified: str = "2026-01-01"
    gated: bool = False
    card_data: Any = None
    license: Any = None


class SpyAPI:
    """Mock hub API: records list_datasets kwargs; per-id dataset objects."""

    def __init__(self, items: List[DS], supports_expand: bool = True):
        self.items = items
        self.calls: List[Dict[str, Any]] = []
        if supports_expand:
            self.list_datasets = self._list_expand  # type: ignore[assignment]
        else:
            self.list_datasets = self._list_plain  # type: ignore[assignment]

    def _list_expand(self, search=None, sort=None, limit=None, expand=None):
        self.calls.append({"sort": sort, "limit": limit, "expand": expand})
        return self.items if sort == "downloads" else []

    def _list_plain(self, search=None, sort=None, limit=None):
        self.calls.append({"sort": sort, "limit": limit, "expand": "<absent>"})
        return self.items if sort == "downloads" else []


def cfg(tmp, tag, **extra):
    c = {
        "top_k": 10,
        "max_samples_per_dataset": 50,
        "eval_holdout_ratio": 0.25,
        "output_dir": str(tmp / f"out-{tag}"),
        "local_llm": {"model": "m", "base_url": "http://127.0.0.1:9/v1", "api_key": "k"},
    }
    c.update(extra)
    return c


def run(c, db, category, rows_by_id, items, loader_override=None, schema=None):
    schema = schema or QA_MAP
    spies = {"llm": 0, "loader": 0}

    def llm_spy(**kw):
        spies["llm"] += 1
        return dict(schema)

    def loader(ds_id, split="train", streaming=True):
        spies["loader"] += 1
        if loader_override is not None:
            return loader_override(ds_id)
        return iter(list(rows_by_id.get(ds_id, [])))

    orig = gh.ask_gemma_schema_map
    gh.ask_gemma_schema_map = llm_spy
    try:
        api = SpyAPI(items)
        res = gh.harvest_category(
            category,
            {"search_query": "q", "modality": "text"},
            c,
            api,
            db,
            dataset_loader=loader,
        )
    finally:
        gh.ask_gemma_schema_map = orig
    return res, spies, api


def read(path):
    p = Path(path)
    if not p.exists():
        return []
    return [json.loads(line) for line in p.read_text(encoding="utf-8").splitlines() if line.strip()]


def row(db, ds_id, category="python"):
    return db.conn.execute(
        "SELECT status, license, attempts, next_eligible_at, schema_json FROM harvested_datasets"
        " WHERE dataset_id=? AND category=?",
        (ds_id, category),
    ).fetchone()


def main():
    tmp = Path(tempfile.mkdtemp(prefix="r8qa_", dir=str(tempfile.gettempdir())))
    print(f"scratch: {tmp}\n")

    # ================= (a) blocked license -> pre-LLM / pre-stream
    db = gh.HarvesterStateDB(str(tmp / "a.db"))
    c = cfg(tmp, "a", license_allowlist=["mit", "apache-2.0"])
    items = [DS("org/nc", "s1", "2026-01-01", card_data=Card("cc-by-nc-4.0"))]
    res, spies, api = run(c, db, "python", {"org/nc": [{"prompt": "p", "solution": CODE_A}]}, items)
    r = row(db, "org/nc")
    check(
        "(a) disallowed license blocked with 0 LLM calls and 0 loader calls",
        r is not None and r[0] == "LICENSE_BLOCKED" and r[1] == "cc-by-nc-4.0"
        and spies == {"llm": 0, "loader": 0} and res["datasets_harvested"] == 0,
        f"row={r[:4] if r else None} spies={spies} summary={res}",
    )
    check(
        "(a) blocked row lives pre-row-loop: no staging, no corpus, no content claims",
        not list((tmp / "out-a" / "python" / "staging").glob("*.jsonl"))
        and not read(tmp / "out-a" / "python" / "train.jsonl")
        and db.lookup_content(sha(CODE_A)) is None,
    )
    check(
        "(a) discovery requested the 4-property expand",
        api.calls and api.calls[0]["expand"] == ["cardData", "gated", "lastModified", "sha"],
        f"expand={api.calls[0]['expand'] if api.calls else None}",
    )
    note(
        "(a) with the SHIPPED default allowlist, cc-by-nc-4.0 is ALLOWED (cc-by* breadth) - "
        f"observed={gh._license_allowed('cc-by-nc-4.0', list(gh.DEFAULT_LICENSE_ALLOWLIST))}; "
        "blocking NC requires narrowing the config list (policy flag)."
    )
    db.close()

    # ================= (b) allowed license proceeds, license persisted
    db = gh.HarvesterStateDB(str(tmp / "b.db"))
    c = cfg(tmp, "b")
    items = [DS("org/mit", "s1", "2026-01-01", card_data=Card("MIT "))]
    res, spies, _ = run(c, db, "python", {"org/mit": [{"prompt": "p", "solution": CODE_A}]}, items)
    r = row(db, "org/mit")
    check(
        "(b) allowed license proceeds to HARVESTED with the license column populated",
        r[0] == "HARVESTED" and r[1] == "MIT" and spies["llm"] == 1 and spies["loader"] == 1
        and len(read(tmp / "out-b" / "python" / "train.jsonl")) + len(read(tmp / "out-b" / "python" / "eval.jsonl")) == 1,
        f"row={r[:4]} spies={spies}",
    )
    check("(b) dataset_row exposes license", db.dataset_row("org/mit", "python")["license"] == "MIT",
          f"dataset_row.license={db.dataset_row('org/mit', 'python')['license']}")
    db.close()

    # ================= (c) matching matrix
    default_list = list(gh.DEFAULT_LICENSE_ALLOWLIST)
    matrix = [
        ("MIT ", default_list, True),
        ("Mit", default_list, True),
        ("  apache-2.0  ", default_list, True),
        ("bsd-2-clause", default_list, True),
        ("bsd-3-clause", default_list, True),
        ("cc-by-4.0", default_list, True),
        ("cc-by-nc-4.0", default_list, True),          # cc-by* breadth (policy flag)
        ("cc-by-nc-4.0", ["mit", "cc-by-4.0"], False),  # narrowed list blocks NC
        ("cc0-1.0", default_list, True),
        ("public-domain", default_list, True),
        ("unlicense", default_list, True),
        ("other", default_list, True),
        ("unknown", default_list, False),
        ("gpl-3.0", default_list, False),
        ("mit | gpl-3.0", default_list, False),         # all-parts rule
        ("mit | apache-2.0", default_list, True),
        ("MIT | Apache-2.0", default_list, True),
        ("bsd-2-clause | gpl-3.0", default_list, False),
    ]
    bad = [(v, pats, exp, gh._license_allowed(v, pats)) for v, pats, exp in matrix
           if gh._license_allowed(v, pats) is not exp]
    check("(c) 18-case matching matrix (case/whitespace/wildcards/multi-license all-parts)", not bad, f"bad={bad}")
    check(
        "(c) multi-license extraction joins with ' | ' from a card list",
        gh._extract_dataset_license(DS("x", card_data=Card(["mit", "apache-2.0"]))) == "mit | apache-2.0"
        and gh._extract_dataset_license(DS("x", card_data=Card(["mit", None, " gpl-3.0 "]))) == "mit | gpl-3.0",
        f"extract={gh._extract_dataset_license(DS('x', card_data=Card(['mit', 'apache-2.0'])))}",
    )

    # ================= (d) missing license under both policies
    db = gh.HarvesterStateDB(str(tmp / "d1.db"))
    res, spies, _ = run(cfg(tmp, "d1"), db, "python", {"org/nolic": [{"prompt": "p", "solution": CODE_A}]},
                        [DS("org/nolic", "s1", "2026-01-01", card_data=None)])
    r = row(db, "org/nolic")
    payload = json.loads(r[4] or "{}")
    check(
        "(d) missing license + allow: proceeds, license NULL, license_warning recorded",
        r[0] == "HARVESTED" and r[1] is None and spies["llm"] == 1
        and payload.get("license_warning") is not None,
        f"row={r[:4]} schema_keys={sorted(payload)}",
    )
    db.close()
    db = gh.HarvesterStateDB(str(tmp / "d2.db"))
    res, spies, _ = run(cfg(tmp, "d2", license_missing_policy="block"), db, "python",
                        {"org/nolic": [{"prompt": "p", "solution": CODE_A}]},
                        [DS("org/nolic", "s1", "2026-01-01", card_data=None)])
    r = row(db, "org/nolic")
    check(
        "(d) missing license + block: LICENSE_BLOCKED pre-stream (0 LLM, 0 loader), license NULL",
        r[0] == "LICENSE_BLOCKED" and r[1] is None and spies == {"llm": 0, "loader": 0},
        f"row={r[:4]} spies={spies}",
    )
    check("(d) block-policy reason is descriptive",
          "license_missing_policy=block" in json.loads(r[4])["reason"], f"reason={json.loads(r[4])['reason'][:80]}")
    db.close()

    # ================= (e) expand fallback at binding level
    no_expand = SpyAPI([DS("org/x", "s1")], supports_expand=False)
    out = list(gh._list_datasets_enriched(no_expand, "q", "downloads", 4))
    check(
        "(e) binding-level TypeError falls back to the plain call",
        len(out) == 1 and no_expand.calls == [{"sort": "downloads", "limit": 4, "expand": "<absent>"}],
        f"calls={no_expand.calls}",
    )

    class HardErrorAPI:
        def __init__(self):
            self.calls = 0

        def list_datasets(self, search=None, sort=None, limit=None, expand=None):
            self.calls += 1
            raise RuntimeError("HTTP 400 Invalid option: expand")

    hard = HardErrorAPI()
    try:
        gh._list_datasets_enriched(hard, "q", "downloads", 4)
        hard_outcome = "no error"
    except Exception as exc:  # noqa: BLE001 - observation
        hard_outcome = f"{type(exc).__name__}: {exc}"
    note(
        f"(e) non-TypeError expand failure is NOT retried by the fallback: {hard_outcome}; "
        f"fetch_top_datasets then swallows it per rank source (category could silently see zero candidates)"
    )
    check(
        "(e) expand composition is exactly cardData+gated+lastModified+sha",
        tuple(gh._LICENSE_EXPAND_PROPERTIES) == ("cardData", "gated", "lastModified", "sha"),
        f"props={gh._LICENSE_EXPAND_PROPERTIES}",
    )
    # gated filter still alive under expand
    db = gh.HarvesterStateDB(str(tmp / "e.db"))
    res, spies, api = run(cfg(tmp, "e"), db, "python", {"org/g": [{"prompt": "p", "solution": CODE_A}]},
                          [DS("org/g", "s1", gated=True, card_data=Card("mit"))])
    check("(e) gated datasets are still filtered when expand is supported (contract property alive)",
          spies["loader"] == 0 and res["datasets_checked"] == 0, f"spies={spies} summary={res}")
    db.close()

    # ================= (f) version stability
    db = gh.HarvesterStateDB(str(tmp / "f.db"))
    blocked = [DS("org/t", "s1", "2026-01-01", card_data=Card("gpl-3.0"))]
    run(cfg(tmp, "f"), db, "python", {"org/t": [{"prompt": "p", "solution": CODE_A}]}, blocked)
    same = db.needs_harvest("org/t", "python", "s1", "2026-01-01")
    changed = db.needs_harvest("org/t", "python", "s2", "2026-02-01")
    check("(f) LICENSE_BLOCKED is version-stable and a sha change re-enables",
          same is False and changed is True, f"same={same} changed={changed}")
    db.close()

    # ================= (g) attempts / streak
    db = gh.HarvesterStateDB(str(tmp / "g.db"))
    rows_g = []
    for i in range(5):
        db.record_result("org/b", "python", "downloads", "s1", "2026-01-01", "LICENSE_BLOCKED",
                         license="gpl-3.0")
        rows_g.append(row(db, "org/b")[:4])
    check(
        "(g) 5x LICENSE_BLOCKED -> attempts 0, next_eligible_at NULL every time",
        all(r[0] == "LICENSE_BLOCKED" and r[2] == 0 and r[3] is None for r in rows_g),
        f"rows={rows_g}",
    )
    db.record_result("org/s", "python", "downloads", "s1", "2026-01-01", "GEMMA_ERROR")
    db.record_result("org/s", "python", "downloads", "s1", "2026-01-01", "GEMMA_ERROR")
    before = row(db, "org/s")[:4]
    db.record_result("org/s", "python", "downloads", "s1", "2026-01-01", "LICENSE_BLOCKED", license="gpl-3.0")
    after = row(db, "org/s")[:4]
    db.record_result("org/s", "python", "downloads", "s1", "2026-01-01", "GEMMA_ERROR")
    after2 = row(db, "org/s")[:4]
    check(
        "(g) LICENSE_BLOCKED resets an existing error streak (attempts 2 -> 0 -> next error at 1)",
        before[2] == 2 and after[2] == 0 and after[3] is None and after2[2] == 1,
        f"before={before} after_block={after} next_error={after2}",
    )
    note("(g) streak RESET on LICENSE_BLOCKED is the coder's flagged choice (preserve would keep attempts).")
    db.close()

    # ================= (h) migrations
    v3 = str(tmp / "v3.db")
    conn = sqlite3.connect(v3)
    conn.execute(
        """
        CREATE TABLE harvested_datasets (
            dataset_id TEXT NOT NULL, category TEXT NOT NULL, rank_source TEXT NOT NULL,
            sha TEXT, last_modified TEXT, status TEXT NOT NULL,
            records_saved INTEGER DEFAULT 0, quarantined INTEGER DEFAULT 0,
            schema_json TEXT, attempts INTEGER DEFAULT 0, next_eligible_at TEXT,
            updated_at TEXT NOT NULL,
            PRIMARY KEY (dataset_id, category)
        )
        """
    )
    conn.execute("INSERT INTO harvested_datasets VALUES ('org/v3','python','downloads','s1','2026-01-01','HARVESTED',7,0,'{}',0,NULL,'2026-01-02')")
    conn.execute("PRAGMA user_version = 3")
    conn.commit()
    conn.close()
    db = gh.HarvesterStateDB(v3)
    ver = db.conn.execute("PRAGMA user_version").fetchone()[0]
    cols = {r[1] for r in db.conn.execute("PRAGMA table_info(harvested_datasets)")}
    seeded = db.conn.execute("SELECT records_saved, license FROM harvested_datasets WHERE dataset_id='org/v3'").fetchone()
    check(
        "(h) v3 -> v4: license column added, data intact, version bumped",
        ver == 4 and "license" in cols and seeded == (7, None),
        f"version={ver} license_col={'license' in cols} seeded={seeded}",
    )
    db.close()
    db = gh.HarvesterStateDB(v3)
    cols2 = {r[1] for r in db.conn.execute("PRAGMA table_info(harvested_datasets)")}
    ver2 = db.conn.execute("PRAGMA user_version").fetchone()[0]
    check("(h) second open is a no-op", ver2 == 4 and cols2 == cols, f"version={ver2}")
    db.close()
    pre = str(tmp / "pre.db")
    conn = sqlite3.connect(pre)
    conn.execute(
        """
        CREATE TABLE harvested_datasets (
            dataset_id TEXT NOT NULL, category TEXT NOT NULL, rank_source TEXT NOT NULL,
            sha TEXT, last_modified TEXT, status TEXT NOT NULL,
            records_saved INTEGER DEFAULT 0, quarantined INTEGER DEFAULT 0,
            schema_json TEXT, updated_at TEXT NOT NULL,
            PRIMARY KEY (dataset_id, category)
        )
        """
    )
    conn.execute("INSERT INTO harvested_datasets VALUES ('org/pre','python','downloads','s1','2026-01-01','HARVESTED',3,0,'{}','2026-01-02')")
    conn.commit()
    conn.close()
    db = gh.HarvesterStateDB(pre)
    cols3 = {r[1] for r in db.conn.execute("PRAGMA table_info(harvested_datasets)")}
    check(
        "(h) pre-R-3 legacy DB chains all migrations to v4",
        db.conn.execute("PRAGMA user_version").fetchone()[0] == 4
        and {"attempts", "next_eligible_at", "license"} <= cols3,
        f"cols_ok={ {'attempts', 'next_eligible_at', 'license'} <= cols3 }",
    )
    db.close()

    # ================= (i) never purges staging
    db = gh.HarvesterStateDB(str(tmp / "i.db"))
    ci = cfg(tmp, "i")
    mit = [DS("org/s", "s1", "2026-01-01", card_data=Card("mit"))]
    run(ci, db, "python", {"org/s": [{"prompt": "p", "solution": CODE_A}]}, mit)
    out_i = tmp / "out-i" / "python"
    v1 = out_i / "staging" / f"{gh._staging_stem('org/s')}@s1.jsonl"
    # decoy for a DIFFERENT dataset (no DB row) - must never be touched by org/s's gate
    decoy = out_i / "staging" / f"{gh._staging_stem('org/other')}@s9.jsonl"
    decoy.write_text(json.dumps({"domain": "python", "header": "h", "full_code": STALE, "unit_tests": [],
                                 "source_dataset": "org/other", "sha": "s9",
                                 "harvested_at": "2026-01-01T00:00:00+00:00"}) + "\n", encoding="utf-8")
    # upstream license turns disallowed at a new version
    res, spies, _ = run(ci, db, "python", {"org/s": [{"prompt": "p", "solution": CODE_A}]},
                        [DS("org/s", "s2", "2026-02-01", card_data=Card("gpl-3.0"))])
    check(
        "(i) license-blocked re-harvest never purges the previous version's staging nor other datasets' staging",
        v1.exists() and decoy.exists() and spies["loader"] == 0
        and sha(CODE_A) in {sha(r["full_code"]) for r in read(out_i / "train.jsonl") + read(out_i / "eval.jsonl")},
        f"v1={v1.exists()} decoy={decoy.exists()} spies={spies}",
    )
    db.close()

    # ================= (j) fail-open coercion
    edges = [
        (None, list(gh.DEFAULT_LICENSE_ALLOWLIST)),
        ([], list(gh.DEFAULT_LICENSE_ALLOWLIST)),
        ("", list(gh.DEFAULT_LICENSE_ALLOWLIST)),
        (["", "  "], list(gh.DEFAULT_LICENSE_ALLOWLIST)),
        (42, list(gh.DEFAULT_LICENSE_ALLOWLIST)),
        ("mit", ["mit"]),
        (["mit", " apache-2.0 ", ""], ["mit", "apache-2.0"]),
        (("bsd-*",), ["bsd-*"]),
    ]
    bad_edges = [(raw, gh._license_allowlist_from_config(raw), exp) for raw, exp in edges
                 if gh._license_allowlist_from_config(raw) != exp]
    check("(j) allowlist coercion edges fall back to the default list without crashing", not bad_edges, f"bad={bad_edges}")

    # ================= (k) bounds
    db = gh.HarvesterStateDB(str(tmp / "k.db"))
    huge = "GPL-" + "x" * 600
    run(cfg(tmp, "k"), db, "python", {"org/k": [{"prompt": "p", "solution": CODE_A}]},
        [DS("org/k", "s1", "2026-01-01", card_data=Card(huge))])
    rk = row(db, "org/k")
    payload = json.loads(rk[4])
    check(
        "(k) 600-char license: status 'LICENSE_BLOCKED' (<=64), license <=500, reason <=500",
        rk[0] == "LICENSE_BLOCKED" and len(rk[0]) <= 64 and len(rk[1]) <= 500 and len(payload["reason"]) <= 500,
        f"status={rk[0]!r} license_len={len(rk[1])} reason_len={len(payload['reason'])}",
    )
    db.close()

    # ================= (l) license threaded to every recording family
    families = {}

    def fam(name, ds, rows, schema=None, loader_override=None, extra_cfg=None):
        db = gh.HarvesterStateDB(str(tmp / f"l_{name}.db"))
        res, spies, _ = run(cfg(tmp, f"l_{name}", **(extra_cfg or {})), db, "python",
                            {ds.id: rows}, [ds], schema=schema, loader_override=loader_override)
        r = row(db, ds.id)
        families[name] = (r[0], r[1]) if r else None
        db.close()

    fam("HARVESTED", DS("org/h", "s1", card_data=Card("mit")), [{"prompt": "p", "solution": CODE_A}])
    fam("LOAD_ERROR", DS("org/le", "s1", card_data=Card("mit")), [],
        loader_override=lambda _id: (_ for _ in ()).throw(RuntimeError("401 gated")))
    # GEMMA_ERROR needs the LLM to raise: do it by hand
    db = gh.HarvesterStateDB(str(tmp / "l_ge2.db"))
    orig = gh.ask_gemma_schema_map
    gh.ask_gemma_schema_map = lambda **kw: (_ for _ in ()).throw(RuntimeError("endpoint down"))
    try:
        gh.harvest_category("python", {"search_query": "q", "modality": "text"},
                            cfg(tmp, "l_ge2"), SpyAPI([DS("org/ge2", "s1", card_data=Card("mit"))]), db,
                            dataset_loader=lambda i, split="train", streaming=True: iter([{"prompt": "p", "solution": CODE_A}]))
    finally:
        gh.ask_gemma_schema_map = orig
    families["GEMMA_ERROR"] = row(db, "org/ge2")[:2]
    db.close()
    fam("SCHEMA_INVALID", DS("org/si", "s1", card_data=Card("mit")), [{"prompt": "p", "solution": CODE_A}],
        schema=dict(QA_MAP, target_col="missing_col"))
    fam("HARVESTED_EMPTY", DS("org/he", "s1", card_data=Card("mit")),
        [{"prompt": "b", "solution": "x" * 2000}])
    fam("REJECTED_BY_GEMMA", DS("org/rj", "s1", card_data=Card("mit")), [{"prompt": "p", "solution": CODE_A}],
        schema=dict(QA_MAP, accept=False))
    fam("EMPTY_DATASET", DS("org/ed", "s1", card_data=Card("mit")), [])
    expect = {
        "HARVESTED": "HARVESTED",
        "LOAD_ERROR": "LOAD_ERROR",
        "GEMMA_ERROR": "GEMMA_ERROR",
        "SCHEMA_INVALID": "SCHEMA_INVALID",
        "HARVESTED_EMPTY": "HARVESTED_EMPTY",
        "REJECTED_BY_GEMMA": "REJECTED_BY_GEMMA",
        "EMPTY_DATASET": "EMPTY_DATASET",
    }
    bad_fam = {k: families.get(k) for k, v in expect.items() if families.get(k) != (v, "mit")}
    check("(l) license threaded to 7 recording families (status, license='mit')", not bad_fam, f"bad={bad_fam}")
    note(f"(l) family rows: {families}")

    # ================= (m) manifest surface
    src = (Path(REPO) / "gemma_dataset_harvester.py").read_text(encoding="utf-8")
    manifest_block = src[src.index('manifest = {"generated_at"'): src.index("manifest_path.write_text")]
    has_license_in_manifest = "license" in manifest_block
    note(
        "(m) harvest_manifest.json is built only from category summaries "
        f"(license appears in the manifest block: {has_license_in_manifest}); "
        "per-dataset license listing is deferred to R-9 by the binding brief"
    )
    mdb = gh.HarvesterStateDB(str(tmp / "m.db"))
    mdb.record_result("org/m", "python", "downloads", "s1", "2026-01-01", "HARVESTED",
                      records_saved=1, license="mit")
    check(
        "(m) the state layer exposes license per dataset (dataset_row), i.e. the data R-9 needs",
        mdb.dataset_row("org/m", "python")["license"] == "mit",
        f"license={mdb.dataset_row('org/m', 'python')['license']}",
    )
    mdb.close()

    print()
    if NOTES:
        print(f"{len(NOTES)} note(s) recorded for the auditor.")
    print(f"FAILURES: {len(FAILS)}")
    for f in FAILS:
        print(f"  - {f}")
    return 1 if FAILS else 0


if __name__ == "__main__":
    sys.exit(main())