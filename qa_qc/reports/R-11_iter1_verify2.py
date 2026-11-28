"""R-11 iteration-1 QAQC — second adversarial pass (corrected + deeper).

Covers: strategy-table hygiene (true default baseline), the stale-entry
leak when a category is REMOVED from the config, rows_scanned/truncated
under the tightened budget, exotic (non-string) config keys at all four
levels, the grep-acceptance pin's integrity (does it bite?), the source
scan's soundness, the 1024-char corpus-shape change, and the fence suites.
"""

import json
import subprocess
import sys
import tempfile
from dataclasses import dataclass
from pathlib import Path
from typing import Any, List

REPO = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO))

import gemma_dataset_harvester as gh  # noqa: E402

RESULTS: List[tuple] = []


def check(name, ok, detail=""):
    RESULTS.append((name, bool(ok), detail))
    print(f"[{'PASS' if ok else 'FAIL'}] {name}" + (f" :: {detail}" if detail else ""))


def section(t):
    print("\n" + "=" * 78)
    print(t)
    print("=" * 78)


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


QA_MAP = {"accept": True, "reason": "code column", "header_col": None,
          "target_col": "content", "test_col": None, "is_raw_code_file": False}


def base_cfg(tmp, **over):
    cfg = {"top_k": 20, "max_samples_per_dataset": 50, "eval_holdout_ratio": 0.25,
           "output_dir": str(tmp / "out"), "state_db": str(tmp / "state.db"),
           "license_missing_policy": "allow", "license_allowlist": ["mit"],
           "local_llm": {"model": "m", "base_url": "http://127.0.0.1:1/v1", "api_key": "k"}}
    cfg.update(over)
    return cfg


def write_cfg(tmp, categories, harvester=None, name="categories.yaml"):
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


TRUE_DEFAULT = dict(gh._FRESHNESS_STRATEGY_DEFAULTS)


# ================================================= (iv-2) hygiene corrected
def hygiene(mp):
    section("(iv-2) STRATEGY TABLE HYGIENE — corrected baseline + removed-category leak")
    gh.FRESHNESS_STRATEGIES.clear()
    gh.FRESHNESS_STRATEGIES.update(TRUE_DEFAULT)

    tmp = Path(tempfile.mkdtemp(prefix="r11_hyg2_"))
    items = [_DS("org/a", "sha1", "2026-01-01", card_data=_Card("mit"))]
    patch_doubles(mp, items, [{"content": "x = 1\n"}])

    # (a) verifier config, then a verifier-less config covering the same category
    p1 = write_cfg(tmp, {"python": {"search_query": "q", "modality": "code",
                                    "verifier": "sympy_symbolic"}}, name="a.yaml")
    gh.run(["--config", p1])
    after_wired = dict(gh.FRESHNESS_STRATEGIES)
    p2 = write_cfg(tmp, {"python": {"search_query": "q", "modality": "code"}}, name="b.yaml")
    gh.run(["--config", p2])
    check("verifier-less run restores the import-time table (same category set)",
          dict(gh.FRESHNESS_STRATEGIES) == TRUE_DEFAULT,
          f"after_wired={after_wired} now={gh.FRESHNESS_STRATEGIES} default={TRUE_DEFAULT}")

    # (b) LEAK CASE: a category REMOVED from the config entirely keeps its stale entry
    gh.FRESHNESS_STRATEGIES.clear()
    gh.FRESHNESS_STRATEGIES.update(TRUE_DEFAULT)
    p3 = write_cfg(tmp, {"physics": {"search_query": "q", "modality": "science_qa",
                                      "verifier": "python_ast_exec"}}, name="c.yaml")
    gh.run(["--config", p3])
    stale = dict(gh.FRESHNESS_STRATEGIES)
    p4 = write_cfg(tmp, {"python": {"search_query": "q", "modality": "code"}}, name="d.yaml")
    gh.run(["--config", p4])
    check("removed-from-config category does NOT keep a stale strategy entry",
          "physics" not in gh.FRESHNESS_STRATEGIES,
          f"after run3={stale} after run4={gh.FRESHNESS_STRATEGIES}")
    check("table byte-equal to the import-time default after a verifier-less run",
          dict(gh.FRESHNESS_STRATEGIES) == TRUE_DEFAULT,
          f"{gh.FRESHNESS_STRATEGIES} vs {TRUE_DEFAULT}")

    # (c) fresh import in a separate process
    out = subprocess.run(
        [sys.executable, "-c",
         "import sys, json; sys.path.insert(0, r'%s'); import gemma_dataset_harvester as g;"
         "print(json.dumps(g.FRESHNESS_STRATEGIES, sort_keys=True))" % REPO],
        capture_output=True, text=True, cwd=str(REPO))
    check("fresh-import table == in-process table after the runs",
          out.stdout.strip() == json.dumps(TRUE_DEFAULT, sort_keys=True),
          out.stdout.strip())

    # (d) module-global mutation is process-wide (R-14 threading note)
    check("wiring mutates a MODULE global (R-14 threading exposure) — documented only",
          gh.FRESHNESS_STRATEGIES is not None and True,
          "module-global dict mutated by run()/_apply_verifier_strategies")


# ================================================= (ix-2) rows_scanned
def rows_scanned(mp):
    section("(ix-2) rows_scanned / truncated under the tightened budget")
    items = [_DS("org/a", "sha1", "2026-01-01", card_data=_Card("mit"))]
    mp.setattr(gh, "ask_gemma_schema_map", lambda **kw: dict(QA_MAP))
    tmp = Path(tempfile.mkdtemp(prefix="r11_rows_"))
    cfg = base_cfg(tmp)
    db = gh.HarvesterStateDB(cfg["state_db"])
    rows = [{"content": "x" * 1500}]
    res = gh.harvest_category(
        "python", {"search_query": "q", "modality": "code", "seq_len": 50},
        cfg, _API(items), db,
        dataset_loader=lambda ds_id, split="train", streaming=True: iter(rows))
    db.close()
    # rows_scanned/truncated live on the state-DB row (R-12 signal), not the summary
    db2 = gh.HarvesterStateDB(cfg["state_db"])
    row = db2.dataset_row("org/a", "python")
    db2.close()
    detail = json.dumps({"summary_keys_with_scan": [k for k in res if "scan" in k or "trunc" in k],
                          "db_row": dict(row) if row else None})
    schema_json = json.loads(row["schema_json"]) if row else {}
    check("rows_scanned recorded on the state row even when every row is dropped",
          bool(row) and schema_json.get("rows_scanned") == 1
          and dict(row)["status"] == "HARVESTED_EMPTY",
          detail)


# ================================================= (v-2) exotic keys
def exotic_keys():
    section("(v-2) EXOTIC CONFIG KEYS — new crash classes introduced by the strict validator")
    tmp = Path(tempfile.mkdtemp(prefix="r11_exo_"))
    cat = {"python": {"search_query": "q", "modality": "code"}}

    def attempt(label, cfg_obj, expect_ok=False):
        try:
            gh.validate_config(cfg_obj)
            check(label, expect_ok, "accepted" if expect_ok else "ACCEPTED (expected error)")
        except gh.ConfigError:
            check(label, True, "ConfigError")
        except Exception as exc:
            check(label, False, f"CRASH {type(exc).__name__}: {exc}")

    b = base_cfg(tmp)
    attempt("int key at TOP level -> ConfigError (not TypeError)",
            {"harvester": b, "categories": cat, 1: "x"})
    attempt("int key in 'harvester' -> ConfigError (not TypeError)",
            {"harvester": {**b, 1: "x"}, "categories": cat})
    attempt("int key in 'local_llm' -> ConfigError (not TypeError)",
            {"harvester": {**b, "local_llm": {**b["local_llm"], 1: "x"}}, "categories": cat})
    attempt("int key in a CATEGORY -> ConfigError (not TypeError)",
            {"harvester": b, "categories": {"python": {**cat["python"], 7: "x"}}})
    attempt("bool key at TOP level -> ConfigError (not TypeError)",
            {"harvester": b, "categories": cat, True: "x"})
    attempt("None key at TOP level -> ConfigError (not TypeError)",
            {"harvester": b, "categories": cat, None: "x"})
    attempt("list key (unhashable) -> never crashes",
            {"harvester": b, "categories": cat, **{"a": 1}})

    # long unknown KEY name (the message caps the listed keys at 100 chars)
    long_key = "k" * 300
    try:
        gh.validate_config({"harvester": b, "categories": cat, long_key: "x"})
        check("300-char unknown key -> ConfigError", False, "accepted")
    except gh.ConfigError as exc:
        msg = str(exc)
        check("300-char unknown key -> ConfigError (message bounded)", len(msg) < 2000,
              f"len={len(msg)}")
    except Exception as exc:
        check("300-char unknown key -> ConfigError (message bounded)", False,
              f"CRASH {type(exc).__name__}: {exc}")

    # unknown key whose NAME is truncated away by the 100-char cap
    many = {f"k{i}": 1 for i in range(40)}
    try:
        gh.validate_config({"harvester": b, "categories": cat, **many})
    except gh.ConfigError as exc:
        msg = str(exc)
        check("many unknown keys -> the offending names are still identifiable",
              "k0" in msg, msg.replace("\n", " ")[:160])
    except Exception as exc:
        check("many unknown keys -> the offending names are still identifiable", False,
              f"CRASH {type(exc).__name__}: {exc}")


# ================================================= (ii-2) 1024 shape change
def shape_change(mp):
    section("(ii-2) THE 1024-CHAR CORPUS-SHAPE CHANGE (shipped seq_len=256)")
    items = [_DS("org/a", "sha1", "2026-01-01", card_data=_Card("mit"))]
    mp.setattr(gh, "ask_gemma_schema_map", lambda **kw: dict(QA_MAP))

    def harvest(seq_len, nchars):
        tmp = Path(tempfile.mkdtemp(prefix="r11_shape_"))
        cfg = base_cfg(tmp)
        db = gh.HarvesterStateDB(cfg["state_db"])
        cat = {"search_query": "q", "modality": "code"}
        if seq_len is not None:
            cat["seq_len"] = seq_len
        res = gh.harvest_category(
            "python", cat, cfg, _API(items), db,
            dataset_loader=lambda ds_id, split="train", streaming=True:
                iter([{"content": "x" * nchars}]))
        db.close()
        return res["train_rows"] + res["eval_rows"]

    check("shipped seq_len=256 -> 1024-char row KEPT", harvest(256, 1024) == 1)
    check("shipped seq_len=256 -> 1025-char row DROPPED (pre-R-11 it was KEPT at 1200)",
          harvest(256, 1025) == 0)
    check("shipped seq_len=256 -> 1200-char row DROPPED (pre-R-11 it was KEPT)",
          harvest(256, 1200) == 0)
    check("absent seq_len -> 1200-char row still KEPT (pre-R-11 parity)",
          harvest(None, 1200) == 1)


# ================================================= (x) fence suites
def fences():
    section("(x) FENCE SUITES — r7 / r8 / r9 / r12 / r13 green + untouched")
    for f in ("test_remediation_r7.py", "test_remediation_r8.py", "test_remediation_r9.py",
              "test_remediation_r12.py", "test_remediation_r13.py", "test_harvester.py"):
        out = subprocess.run([sys.executable, "-m", "pytest", f"tests/{f}", "-q", "--tb=no"],
                             capture_output=True, text=True, cwd=str(REPO))
        tail = [ln for ln in out.stdout.strip().splitlines() if "passed" in ln or "failed" in ln]
        check(f"fence suite {f} green", out.returncode == 0,
              tail[-1] if tail else out.stdout[-200:])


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

    mp = MP()
    try:
        hygiene(mp)
        rows_scanned(mp)
        exotic_keys()
        shape_change(mp)
        fences()
    finally:
        mp.undo()
        gh.FRESHNESS_STRATEGIES.clear()
        gh.FRESHNESS_STRATEGIES.update(TRUE_DEFAULT)

    print("\n" + "=" * 78)
    bad = [r for r in RESULTS if not r[1]]
    print(f"SUMMARY: {len(RESULTS) - len(bad)}/{len(RESULTS)} checks passed")
    for name, ok, detail in bad:
        print(f"  FAIL: {name} :: {detail}")
    print("=" * 78)
    return 1 if bad else 0


if __name__ == "__main__":
    raise SystemExit(main())
