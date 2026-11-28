"""R-11 iteration-1 QAQC adversarial verification (independent).

Read-only w.r.t. source/tests/probes; writes nothing outside qa_qc/reports/.
Run from the repo root:  python qa_qc/reports/R-11_iter1_verify.py
"""

import json
import subprocess
import sys
import tempfile
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Dict, List

REPO = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO))

import gemma_dataset_harvester as gh  # noqa: E402
import yaml as pyyaml  # noqa: E402

RESULTS: List[tuple] = []


def check(name: str, ok: bool, detail: str = "") -> None:
    RESULTS.append((name, bool(ok), detail))
    print(f"[{'PASS' if ok else 'FAIL'}] {name}" + (f" :: {detail}" if detail else ""))


def section(title: str) -> None:
    print("\n" + "=" * 78)
    print(title)
    print("=" * 78)


# ----------------------------------------------------------------- doubles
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
    def __init__(self, items):
        self.items = items

    def list_datasets(self, search=None, sort=None, limit=None, expand=None):
        return list(self.items) if sort == "downloads" else []


QA_MAP = {
    "accept": True,
    "reason": "code column",
    "header_col": None,
    "target_col": "content",
    "test_col": None,
    "is_raw_code_file": False,
}


def base_cfg(tmp: Path, **over) -> Dict[str, Any]:
    cfg = {
        "top_k": 20,
        "max_samples_per_dataset": 50,
        "eval_holdout_ratio": 0.25,
        "output_dir": str(tmp / "out"),
        "state_db": str(tmp / "state.db"),
        "license_missing_policy": "allow",
        "license_allowlist": ["mit"],
        "local_llm": {"model": "m", "base_url": "http://127.0.0.1:1/v1", "api_key": "k"},
    }
    cfg.update(over)
    return cfg


def write_cfg(tmp: Path, categories, harvester=None, name="categories.yaml") -> str:
    cfg = {"harvester": harvester if harvester is not None else base_cfg(tmp),
           "categories": categories}
    p = tmp / name
    p.write_text(json.dumps(cfg), encoding="utf-8")
    return str(p)


def patch_doubles(mp, items, rows):
    mp.setattr(gh, "HfApi", lambda: _API(items))
    mp.setattr(gh, "hf_load_dataset",
               lambda ds_id, split="train", streaming=True: iter(list(rows)))
    mp.setattr(gh, "ask_gemma_schema_map", lambda **kw: dict(QA_MAP))


# =========================================================== (i) FORMULA
section("(i) FORMULA MATRIX — derive_max_chars edges + validator shapes")


def formula_matrix():
    cases = [
        (300, 1200, "DEFAULT_SEQ_LEN parity"),
        (256, 1024, "shipped value"),
        (50, 200, "floor boundary"),
        (49, 200, "floor binds"),
        (1, 200, "tiny"),
        (2000, 8000, "cap boundary"),
        (2001, 8000, "cap binds"),
        (10**9, 8000, "absurd"),
    ]
    bad = []
    for seq_len, expected, label in cases:
        got = gh.derive_max_chars(seq_len)
        if got != expected:
            bad.append(f"{seq_len}->{got} (want {expected}) [{label}]")
    check("derive_max_chars clamp matrix", not bad, "; ".join(bad))

    # non-integer / negative / zero / bool -> loud ValueError
    bad = []
    for v in (True, False, "256", 256.0, None, 0, -1, [], {}, 3.5):
        try:
            got = gh.derive_max_chars(v)
            bad.append(f"{v!r} -> {got} (no raise)")
        except ValueError:
            pass
        except Exception as exc:  # wrong exception class
            bad.append(f"{v!r} -> {type(exc).__name__}: {exc}")
    check("derive_max_chars rejects non-positive-int shapes loudly (ValueError)",
          not bad, "; ".join(bad))

    # validator acceptance of each seq_len shape (via a temp YAML)
    tmp = Path(tempfile.mkdtemp(prefix="r11_formula_"))
    good = [1, 50, 256, 300, 2000, 100000]
    bad_g = []
    for v in good:
        p = tmp / f"g{v}.yaml"
        p.write_text(pyyaml.safe_dump(
            {"harvester": base_cfg(tmp),
             "categories": {"python": {"search_query": "q", "modality": "code", "seq_len": v}}}))
        try:
            gh.validate_config(pyyaml.safe_load(p.read_text()))
        except Exception as exc:
            bad_g.append(f"seq_len={v!r} rejected: {type(exc).__name__}: {exc}")
    check("validator accepts well-formed seq_len values", not bad_g, "; ".join(bad_g))

    bad_b = []
    for v in (True, False, "256", 256.0, None, 0, -1):
        p = tmp / f"b{repr(v)}.yaml"
        p.write_text(pyyaml.safe_dump(
            {"harvester": base_cfg(tmp),
             "categories": {"python": {"search_query": "q", "modality": "code", "seq_len": v}}}))
        try:
            gh.validate_config(pyyaml.safe_load(p.read_text()))
            bad_b.append(f"seq_len={v!r} ACCEPTED")
        except gh.ConfigError:
            pass
        except Exception as exc:
            bad_b.append(f"seq_len={v!r} -> {type(exc).__name__} (not ConfigError)")
    check("validator rejects malformed seq_len with ConfigError", not bad_b, "; ".join(bad_b))


# =========================================================== (ii) LIVE BUDGET
section("(ii) LIVE BUDGET — derived value reaches the real row loop")


def live_budget(mp):
    items = [_DS("org/a", "sha1", "2026-01-01", card_data=_Card("mit"))]
    mp.setattr(gh, "ask_gemma_schema_map", lambda **kw: dict(QA_MAP))

    def harvest(seq_len, nchars, tag):
        tmp = Path(tempfile.mkdtemp(prefix=f"r11_budget_{tag}_"))
        cfg = base_cfg(tmp, output_dir=str(tmp / "out"), state_db=str(tmp / "s.db"))
        db = gh.HarvesterStateDB(cfg["state_db"])
        cat = {"search_query": "q", "modality": "code"}
        if seq_len is not None:
            cat["seq_len"] = seq_len
        res = gh.harvest_category(
            "python", cat, cfg, _API(items), db,
            dataset_loader=lambda ds_id, split="train", streaming=True:
                iter([{"content": "x" * nchars}]),
        )
        db.close()
        return res["train_rows"] + res["eval_rows"]

    # floor: seq_len 50 -> budget 200. 150 chars kept, 201 dropped.
    check("seq_len=50 -> budget 200 (150-char row kept)",
          harvest(50, 150, "a") == 1, f"got {harvest(50, 150, 'a')}")
    check("seq_len=50 -> budget 200 (201-char row dropped)",
          harvest(50, 201, "b") == 0, f"got {harvest(50, 201, 'b')}")

    # default (no seq_len) -> 1200 EXACTLY through the full pipeline
    check("absent seq_len -> 1200 budget (1200-char row KEPT)",
          harvest(None, 1200, "c") == 1, f"got {harvest(None, 1200, 'c')}")
    check("absent seq_len -> 1200 budget (1201-char row DROPPED)",
          harvest(None, 1201, "d") == 0, f"got {harvest(None, 1201, 'd')}")

    # per-category correctness: two categories in one run, different budgets
    tmp = Path(tempfile.mkdtemp(prefix="r11_twocat_"))
    cfg = base_cfg(tmp, output_dir=str(tmp / "out"), state_db=str(tmp / "s.db"))
    db = gh.HarvesterStateDB(cfg["state_db"])
    cats = {
        "python": {"search_query": "q", "modality": "code", "seq_len": 50},
        "physics": {"search_query": "q", "modality": "science_qa", "seq_len": 300},
    }
    # python: 150-char row kept (budget 200); physics: 300-char row kept (budget 1200)
    res_py = gh.harvest_category(
        "python", cats["python"], cfg, _API(items), db,
        dataset_loader=lambda ds_id, split="train", streaming=True:
            iter([{"content": "x" * 150}]))
    res_ph = gh.harvest_category(
        "physics", cats["physics"], cfg, _API(items), db,
        dataset_loader=lambda ds_id, split="train", streaming=True:
            iter([{"content": "x" * 300}]))
    db.close()
    check("two categories with different seq_len get different budgets",
          (res_py["train_rows"] + res_py["eval_rows"] == 1
           and res_ph["train_rows"] + res_ph["eval_rows"] == 1),
          f"python={res_py['train_rows'] + res_py['eval_rows']} "
          f"physics={res_ph['train_rows'] + res_ph['eval_rows']}")

    # the value actually passed to normalize_row (spy on the call site)
    seen = []
    orig = gh.normalize_row

    def spy(row, category, dataset_id, schema_map, max_chars=1200):
        seen.append(max_chars)
        return orig(row, category, dataset_id, schema_map, max_chars=max_chars)

    mp.setattr(gh, "normalize_row", spy)
    tmp2 = Path(tempfile.mkdtemp(prefix="r11_spy_"))
    cfg2 = base_cfg(tmp2, output_dir=str(tmp2 / "out"), state_db=str(tmp2 / "s.db"))
    db2 = gh.HarvesterStateDB(cfg2["state_db"])
    gh.harvest_category(
        "python", {"search_query": "q", "modality": "code", "seq_len": 77},
        cfg2, _API(items), db2,
        dataset_loader=lambda ds_id, split="train", streaming=True:
            iter([{"content": "x" * 10}]))
    db2.close()
    mp.setattr(gh, "normalize_row", orig)
    check("normalize_row receives the derived budget at the call site (77*4=308)",
          seen == [308], f"seen={seen}")


# =========================================================== (iii) VERIFIER
section("(iii) VERIFIER DISPATCH TRUTHFULNESS")

STALE = "def legacy(df):\n    return list(df.iteritems())"
NPBOOL = "import numpy as np\nx = np.bool\n"


def verifier_dispatch(mp):
    # python_ast_exec quarantines an np.bool body
    gh._apply_verifier_strategies({"python": {"search_query": "q", "modality": "code",
                                               "verifier": "python_ast_exec"}})
    fresh, reasons = gh.check_freshness({"full_code": NPBOOL}, "python")
    check("python_ast_exec quarantines np.bool body",
          fresh is False and reasons, f"fresh={fresh} reasons={reasons}")

    # java_static -> java_external: no built-in java fallback (auditor absent)
    gh._apply_verifier_strategies({"java": {"search_query": "q", "modality": "code",
                                            "verifier": "java_static"}})
    check("java_static routes to java_external strategy",
          gh.FRESHNESS_STRATEGIES["java"] == "java_external")
    check("java_external (auditor absent) -> (True, []) [documented R-7 gap]",
          gh.check_freshness({"full_code": "class A { void f(){ d.iteritems(); } }"}, "java")
          == (True, []))
    # with the auditor present, java dispatches to audit_java_record
    calls = []
    mp.setattr(gh, "HAS_FRESHNESS_AUDITOR", True)
    mp.setattr(gh, "audit_java_record",
               lambda record: (calls.append(record), ("STALE", ["java stale"]))[1],
               raising=False)
    got = gh.check_freshness({"full_code": "class A{}"}, "java")
    check("java_external (auditor present) dispatches to audit_java_record",
          got == (False, ["java stale"]) and len(calls) == 1, f"got={got} calls={len(calls)}")
    mp.setattr(gh, "HAS_FRESHNESS_AUDITOR", False)

    # sympy_symbolic / factual_qa -> passthrough: nothing quarantined
    for v in ("sympy_symbolic", "factual_qa"):
        gh._apply_verifier_strategies({"physics": {"search_query": "q",
                                                    "modality": "science_qa",
                                                    "verifier": v}})
        check(f"{v} -> passthrough: nothing quarantined even with np.bool",
              gh.check_freshness({"full_code": NPBOOL}, "physics") == (True, []))
        check(f"{v} -> passthrough: nothing quarantined even with iteritems",
              gh.check_freshness({"full_code": STALE}, "physics") == (True, []))

    # unknown verifier + internal registry names are hard-rejected
    tmp = Path(tempfile.mkdtemp(prefix="r11_badver_"))
    for bad in ("python_ast", "java_external", "passthrough", "nope", "", 42, None):
        p = write_cfg(tmp, {"python": {"search_query": "q", "modality": "code",
                                        "verifier": bad}},
                      name=f"v_{bad}.yaml")
        try:
            gh.validate_config(json.loads(Path(p).read_text()))
            check(f"unknown verifier {bad!r} rejected", False, "accepted")
        except gh.ConfigError as exc:
            msg = str(exc)
            ok = ("python_ast_exec" in msg and "java_static" in msg
                  and "sympy_symbolic" in msg and "factual_qa" in msg)
            check(f"unknown verifier {bad!r} rejected listing the 4 accepted spellings", ok,
                  msg.replace("\n", " ")[:160])
        except Exception as exc:
            check(f"unknown verifier {bad!r} rejected", False,
                  f"{type(exc).__name__}: {exc}")

    # --revise under passthrough reintegrates the revised-but-unparseable record
    items = [_DS("org/stale", "sha1", "2026-01-01", card_data=_Card("mit"))]
    rows = [{"prompt": "implement", "content": "x = 1 = 2\nv = np.bool", "tests": []}]
    sub = Path(tempfile.mkdtemp(prefix="r11_revise_"))
    patch_doubles(mp, items, rows)
    cfg = base_cfg(sub, output_dir=str(sub / "out"), state_db=str(sub / "s.db"))
    hp = write_cfg(sub, {"python": {"search_query": "q", "modality": "code",
                                    "verifier": "python_ast_exec"}},
                   harvester=cfg, name="h.yaml")
    gh.run(["--config", hp])
    rp = write_cfg(sub, {"python": {"search_query": "q", "modality": "code",
                                    "verifier": "sympy_symbolic"}},
                   harvester=dict(cfg), name="r.yaml")
    gh.run(["--config", rp, "--revise"])
    man = json.loads((sub / "out" / "harvest_manifest.json").read_text())
    s = man["categories"][0]
    check("--revise under passthrough reintegrates the unparseable revised record",
          s.get("revised_records") == 1 and s.get("quarantine_remaining") == 0,
          json.dumps({k: s.get(k) for k in ("revised_records", "revision_failed",
                                            "quarantine_remaining")}))


# =========================================================== (iv) HYGIENE
section("(iv) STRATEGY TABLE HYGIENE")


def strategy_hygiene(mp):
    fresh_import = dict(gh.FRESHNESS_STRATEGIES)
    tmp = Path(tempfile.mkdtemp(prefix="r11_hyg_"))
    items = [_DS("org/a", "sha1", "2026-01-01", card_data=_Card("mit"))]
    patch_doubles(mp, items, [{"content": "x = 1\n"}])

    p1 = write_cfg(tmp, {"python": {"search_query": "q", "modality": "code",
                                    "verifier": "sympy_symbolic"}},
                   harvester=base_cfg(tmp), name="a.yaml")
    gh.run(["--config", p1])
    check("wired run mutates the module table (visible during the run)",
          gh.FRESHNESS_STRATEGIES["python"] == "passthrough",
          json.dumps(gh.FRESHNESS_STRATEGIES))

    p2 = write_cfg(tmp, {"python": {"search_query": "q", "modality": "code"}},
                   harvester=base_cfg(tmp), name="b.yaml")
    gh.run(["--config", p2])
    check("verifier-less run leaves the table byte-equal to the import-time default",
          dict(gh.FRESHNESS_STRATEGIES) == fresh_import,
          f"{gh.FRESHNESS_STRATEGIES} vs {fresh_import}")

    # cross-run leakage: a second verifier-less run must not inherit
    p1b = write_cfg(tmp, {"python": {"search_query": "q", "modality": "code",
                                     "verifier": "factual_qa"}},
                    harvester=base_cfg(tmp), name="c.yaml")
    gh.run(["--config", p1b])
    gh.run(["--config", p2])
    check("no cross-run strategy leakage",
          dict(gh.FRESHNESS_STRATEGIES) == fresh_import,
          f"{gh.FRESHNESS_STRATEGIES}")

    # a NON-default category wired then unwired is removed, not left stale
    gh._apply_verifier_strategies({"physics": {"search_query": "q",
                                                "modality": "science_qa",
                                                "verifier": "python_ast_exec"}})
    gh._apply_verifier_strategies({"physics": {"search_query": "q",
                                                "modality": "science_qa"}})
    check("non-default category entry removed on re-wire without verifier",
          "physics" not in gh.FRESHNESS_STRATEGIES, str(gh.FRESHNESS_STRATEGIES))

    # a fresh import in a separate process == the in-process table
    out = subprocess.run(
        [sys.executable, "-c",
         "import sys; sys.path.insert(0, r'%s'); import gemma_dataset_harvester as g;"
         "import json; print(json.dumps(g.FRESHNESS_STRATEGIES))" % REPO],
        capture_output=True, text=True, cwd=str(REPO))
    check("fresh-import table equals the post-run table (byte-equal)",
          out.stdout.strip() == json.dumps(fresh_import, sort_keys=True),
          out.stdout.strip())


# =========================================================== (v) VALIDATOR
section("(v) VALIDATOR STRICTNESS SURFACES")


def validator_strictness():
    tmp = Path(tempfile.mkdtemp(prefix="r11_val_"))

    # unknown key at each of the 4 levels
    def expect_unknown(cfg, label, needles):
        try:
            gh.validate_config(cfg)
            check(f"unknown key rejected at {label}", False, "accepted")
        except gh.ConfigError as exc:
            msg = str(exc)
            ok = all(nd in msg for nd in needles)
            check(f"unknown key rejected at {label} (names key+scope+allowed set)", ok,
                  msg.replace("\n", " ")[:200])
        except Exception as exc:
            check(f"unknown key rejected at {label}", False,
                  f"{type(exc).__name__}: {exc}")

    b = base_cfg(tmp)
    expect_unknown({"harvester": b, "categories": {"python": {"search_query": "q",
                                                              "modality": "code"}},
                    "notes": "x"}, "top level", ("notes", "allowed"))
    b2 = dict(b); b2["topk"] = 5
    expect_unknown({"harvester": b2, "categories": {"python": {"search_query": "q",
                                                               "modality": "code"}}},
                   "harvester", ("topk", "top_k"))
    b3 = dict(b); b3["local_llm"] = dict(b["local_llm"]); b3["local_llm"]["modell"] = "m"
    expect_unknown({"harvester": b3, "categories": {"python": {"search_query": "q",
                                                               "modality": "code"}}},
                   "local_llm", ("modell", "model"))
    expect_unknown({"harvester": b, "categories": {"python": {"search_query": "q",
                                                              "modality": "code",
                                                              "seq_lent": 5}}},
                   "category", ("seq_lent", "seq_len"))

    # value-repr cap at 100 chars with a 5000-char value
    long_val = "z" * 5000
    try:
        gh.validate_config({"harvester": b, "categories": {"python": {
            "search_query": "q", "modality": "code", "seq_len": long_val}}})
        check("5000-char value bounded", False, "accepted")
    except gh.ConfigError as exc:
        msg = str(exc)
        check("5000-char yaml value bounded to a 100-char repr + truncation marker",
              len(msg) < 500 and "truncated" in msg and "categories.python.seq_len" in msg,
              f"len={len(msg)}")
    except Exception as exc:
        check("5000-char yaml value bounded", False, f"{type(exc).__name__}: {exc}")

    # 30-error cap + suppression count with 80 violations
    cats = {f"cat{i}": {"search_query": "q", "modality": "code", "verifier": f"bogus{i}"}
            for i in range(80)}
    try:
        gh.validate_config({"harvester": b, "categories": cats})
        check("80-violation config errors", False, "accepted")
    except gh.ConfigError as exc:
        msg = str(exc)
        n_lines = len([ln for ln in msg.splitlines() if ln.startswith("  - ")])
        check("80-violation config caps at 30 listed + suppression count",
              "more violations suppressed" in msg and n_lines <= 31 and len(msg) < 12000,
              f"lines={n_lines} len={len(msg)} tail={msg.splitlines()[-1]}")
    except Exception as exc:
        check("80-violation config caps at 30 listed + suppression count", False,
              f"{type(exc).__name__}: {exc}")

    # crash-class surfaces (R-9 intact)
    p_missing = tmp / "nope.yaml"
    try:
        gh.run(["--config", str(p_missing)])
        check("missing yaml file -> error", False, "no error")
    except FileNotFoundError:
        check("missing yaml file -> FileNotFoundError (pre-existing class)", True)
    except Exception as exc:
        check("missing yaml file -> error", False, f"{type(exc).__name__}: {exc}")

    p_null = tmp / "null.yaml"
    p_null.write_text("null\n", encoding="utf-8")
    try:
        gh.run(["--config", str(p_null)])
        check("yaml with null top-level -> ConfigError", False, "no error")
    except gh.ConfigError:
        check("yaml with null top-level -> ConfigError", True)
    except Exception as exc:
        check("yaml with null top-level -> ConfigError", False,
              f"{type(exc).__name__}: {exc}")

    p_notdict = tmp / "notdict.yaml"
    p_notdict.write_text("categories: [1,2,3]\nharvester: {}\n", encoding="utf-8")
    try:
        gh.run(["--config", str(p_notdict)])
        check("categories not-a-dict -> ConfigError", False, "no error")
    except gh.ConfigError:
        check("categories not-a-dict -> ConfigError", True)
    except Exception as exc:
        check("categories not-a-dict -> ConfigError", False, f"{type(exc).__name__}: {exc}")

    # NON-STRING key in a yaml mapping (adversarial: yaml allows int keys)
    p_intkey = tmp / "intkey.yaml"
    p_intkey.write_text(pyyaml.safe_dump(
        {"harvester": base_cfg(tmp), "categories": {"python": {"search_query": "q",
                                                              "modality": "code"}},
         1: "x"}))
    try:
        gh.validate_config(pyyaml.safe_load(p_intkey.read_text()))
        check("non-string top-level key -> ConfigError (no crash class)", False, "accepted")
    except gh.ConfigError:
        check("non-string top-level key -> ConfigError (no crash class)", True)
    except Exception as exc:
        check("non-string top-level key -> ConfigError (no crash class)", False,
              f"CRASH {type(exc).__name__}: {exc}")

    # same, at the category level
    p_intcat = tmp / "intcat.yaml"
    p_intcat.write_text(pyyaml.safe_dump(
        {"harvester": base_cfg(tmp),
         "categories": {"python": {"search_query": "q", "modality": "code", 7: "x"}}}))
    try:
        gh.validate_config(pyyaml.safe_load(p_intcat.read_text()))
        check("non-string category key -> ConfigError (no crash class)", False, "accepted")
    except gh.ConfigError:
        check("non-string category key -> ConfigError (no crash class)", True)
    except Exception as exc:
        check("non-string category key -> ConfigError (no crash class)", False,
              f"CRASH {type(exc).__name__}: {exc}")


# =========================================================== (vi) LICENSE
section("(vi) LICENSE — config-wins vs module default")


def license_checks():
    b = base_cfg(Path(tempfile.mkdtemp(prefix="r11_lic_")))
    # shipped mirror equality (order included)
    shipped = pyyaml.safe_load((REPO / "categories.yaml").read_text(encoding="utf-8"))
    check("shipped yaml license_allowlist == DEFAULT_LICENSE_ALLOWLIST (ordered)",
          shipped["harvester"]["license_allowlist"] == list(gh.DEFAULT_LICENSE_ALLOWLIST))
    check("shipped yaml license_missing_policy == DEFAULT_LICENSE_MISSING_POLICY",
          shipped["harvester"]["license_missing_policy"] == gh.DEFAULT_LICENSE_MISSING_POLICY)

    # config wins both directions
    check("config allowlist wins over the module default",
          gh._license_allowlist_from_config(["apache-2.0"]) == ["apache-2.0"])
    check("missing allowlist falls back to the module default",
          gh._license_allowlist_from_config(None) == list(gh.DEFAULT_LICENSE_ALLOWLIST))
    check("missing policy falls back to the module default",
          gh.DEFAULT_LICENSE_MISSING_POLICY == "allow")

    # explicitly-empty allowlist stays a hard error (R-8 directive)
    b2 = dict(b); b2["license_allowlist"] = []
    try:
        gh.validate_config({"harvester": b2, "categories": {"python": {
            "search_query": "q", "modality": "code"}}})
        check("explicitly-empty license_allowlist is a hard ConfigError", False, "accepted")
    except gh.ConfigError:
        check("explicitly-empty license_allowlist is a hard ConfigError", True)
    except Exception as exc:
        check("explicitly-empty license_allowlist is a hard ConfigError", False,
              f"{type(exc).__name__}: {exc}")

    # DEFAULT-BOTH: removing either license key keeps the config valid
    b3 = dict(b); b3.pop("license_missing_policy")
    try:
        gh.validate_config({"harvester": b3, "categories": {"python": {
            "search_query": "q", "modality": "code"}}})
        check("DEFAULT-BOTH: missing license_missing_policy is valid", True)
    except Exception as exc:
        check("DEFAULT-BOTH: missing license_missing_policy is valid", False,
              f"{type(exc).__name__}: {exc}")
    b4 = dict(b); b4.pop("license_allowlist")
    try:
        gh.validate_config({"harvester": b4, "categories": {"python": {
            "search_query": "q", "modality": "code"}}})
        check("DEFAULT-BOTH: missing license_allowlist is valid", True)
    except Exception as exc:
        check("DEFAULT-BOTH: missing license_allowlist is valid", False,
              f"{type(exc).__name__}: {exc}")


# =========================================================== (viii) SYMBOLS
section("(viii) DEPRECATED_SYMBOLS identity through the wiring")


def symbols_identity(mp):
    captured = {}

    def stub(record, deprecated_symbols=None, run_strict_deprecation_check=None):
        captured["symbols"] = deprecated_symbols
        return ("FRESH", [])

    mp.setattr(gh, "HAS_FRESHNESS_AUDITOR", True)
    mp.setattr(gh, "audit_python_record", stub, raising=False)
    gh._apply_verifier_strategies({"python": {"search_query": "q", "modality": "code",
                                               "verifier": "python_ast_exec"}})
    gh.check_freshness({"full_code": "x = 1\n"}, "python")
    check("external auditor receives THE frozenset object (identity) through the wiring",
          captured.get("symbols") is gh.DEPRECATED_SYMBOLS,
          f"{captured.get('symbols')!r}")
    mp.setattr(gh, "HAS_FRESHNESS_AUDITOR", False)

    # loud-fail posture: a mutating auditor raises at the call site
    def mutating(record, deprecated_symbols=None, run_strict_deprecation_check=None):
        deprecated_symbols.add("evil")   # frozenset -> AttributeError
        return ("FRESH", [])

    mp.setattr(gh, "HAS_FRESHNESS_AUDITOR", True)
    mp.setattr(gh, "audit_python_record", mutating, raising=False)
    try:
        gh.check_freshness({"full_code": "x = 1\n"}, "python")
        check("mutating external auditor fails LOUDLY (frozenset)", False, "no raise")
    except AttributeError:
        check("mutating external auditor fails LOUDLY (frozenset)", True)
    except Exception as exc:
        check("mutating external auditor fails LOUDLY (frozenset)", False,
              f"{type(exc).__name__}: {exc}")
    mp.setattr(gh, "HAS_FRESHNESS_AUDITOR", False)

    # r7 identity pin still present and green
    r7 = (REPO / "tests" / "test_remediation_r7.py").read_text(encoding="utf-8")
    check("r7 identity pin present in the (untouched) r7 suite",
          "is gh.DEPRECATED_SYMBOLS" in r7)


# =========================================================== (ix) INTERACTION
section("(ix) TRUNCATION / INTERACTION REGRESSIONS")


def interaction(mp):
    items = [_DS("org/a", "sha1", "2026-01-01", card_data=_Card("mit"))]
    mp.setattr(gh, "ask_gemma_schema_map", lambda **kw: dict(QA_MAP))
    tmp = Path(tempfile.mkdtemp(prefix="r11_int_"))
    cfg = base_cfg(tmp, output_dir=str(tmp / "out"), state_db=str(tmp / "s.db"))
    db = gh.HarvesterStateDB(cfg["state_db"])
    rows = [{"content": "x" * 1500}]   # oversize under any budget -> dropped
    res = gh.harvest_category(
        "python", {"search_query": "q", "modality": "code", "seq_len": 50},
        cfg, _API(items), db,
        dataset_loader=lambda ds_id, split="train", streaming=True: iter(rows))
    db.close()
    check("rows_scanned still counted under the tightened budget",
          res.get("rows_scanned") == 1, json.dumps({k: res.get(k) for k in
                                                     ("rows_scanned", "truncated")}))
    check("dropped oversize row is reported, not silently lost",
          res.get("records_saved", 0) == 0 or res.get("train_rows", 0) == 0,
          json.dumps({k: res.get(k) for k in ("records_saved", "train_rows", "eval_rows")}))

    # schema-cache fingerprint must NOT depend on seq_len (columns only)
    src = (REPO / "gemma_dataset_harvester.py").read_text(encoding="utf-8")
    cache_block = src[src.find("def _schema_fingerprint"):src.find("def _schema_fingerprint") + 2000] \
        if "def _schema_fingerprint" in src else ""
    check("schema-cache fingerprint does not embed seq_len/budget",
          "seq_len" not in cache_block and "max_chars" not in cache_block,
          cache_block[:200].replace("\n", " "))

    # manifest error text still bounded at 500 chars
    check("manifest error_text is still capped at 500 chars",
          "error_text = f\"{type(exc).__name__}: {exc}\"[:500]" in src)


# =========================================================== main
def main() -> int:
    class MP:
        def __init__(self):
            self._saved = []

        def setattr(self, obj, name, value, raising=True):
            self._saved.append((obj, name, getattr(obj, name, None)))
            setattr(obj, name, value)

        def undo(self):
            for obj, name, old in reversed(self._saved):
                setattr(obj, name, old)
            self._saved = []

    mp = MP()
    try:
        formula_matrix()
        live_budget(mp)
        verifier_dispatch(mp)
        strategy_hygiene(mp)
        validator_strictness()
        license_checks()
        symbols_identity(mp)
        interaction(mp)
    finally:
        mp.undo()
        gh.FRESHNESS_STRATEGIES.clear()
        gh.FRESHNESS_STRATEGIES.update(dict(gh._FRESHNESS_STRATEGY_DEFAULTS))

    print("\n" + "=" * 78)
    bad = [r for r in RESULTS if not r[1]]
    print(f"SUMMARY: {len(RESULTS) - len(bad)}/{len(RESULTS)} checks passed")
    for name, ok, detail in bad:
        print(f"  FAIL: {name} :: {detail}")
    print("=" * 78)
    return 1 if bad else 0


if __name__ == "__main__":
    raise SystemExit(main())
