"""
R-11 iteration-2 QAQC adversarial verification (independent, read-only).

Scope: re-check the TWO iteration-1 blocking findings (F1 non-string config
key -> raw TypeError; F2 verifier-less run did not restore the import-time
strategy table) plus the full adversarial surface the cycle asks for.

Run from the repo root:  python qa_qc/reports/R-11_iter2_verify.py

Writes nothing outside qa_qc/reports/.  Never modifies source/test/probe files.
"""
import json
import subprocess
import sys
import tempfile
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Dict, List
from unittest import mock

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
    "accept": True, "reason": "code column", "header_col": None,
    "target_col": "content", "test_col": None, "is_raw_code_file": False,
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


def cats(**over) -> Dict[str, Any]:
    c = {"search_query": "q", "modality": "code"}
    c.update(over)
    return c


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


def import_time_snapshot() -> Dict[str, str]:
    """The FRESH-PROCESS import-time contents of FRESHNESS_STRATEGIES.

    Read from a separate interpreter so the baseline can never be polluted by
    this process's own earlier runs (the iter-1 script's baseline was taken
    mid-process and was polluted -> artefact limitation, not a product defect).
    """
    out = subprocess.run(
        [sys.executable, "-c",
         "import sys, json; sys.path.insert(0, r'%s');"
         "import gemma_dataset_harvester as g;"
         "print(json.dumps(g.FRESHNESS_STRATEGIES))" % REPO],
        capture_output=True, text=True, cwd=str(REPO))
    return json.loads(out.stdout.strip())


# =========================================================== (A) F1 shapes
def f1_key_shapes():
    section("(A) F1 — non-string config keys at ALL FOUR validator levels")
    shapes = [
        ("int", 42), ("bool-True", True), ("bool-False", False),
        ("None", None), ("float", 3.14), ("bytes", b"\x01\x02"),
        ("tuple", (1, 2)), ("str-digit", "42"), ("str-bool", "True"),
        ("empty-str", ""), ("long-str", "K" * 300), ("newline-str", "a\nb"),
    ]
    levels = ["top-level", "harvester", "local_llm", "category"]
    bad = []
    for level in levels:
        for label, key in shapes:
            if level == "top-level":
                cfg = {"harvester": base_cfg(Path(tempfile.gettempdir())),
                       "categories": {"python": cats()}, key: "typo"}
            elif level == "harvester":
                h = base_cfg(Path(tempfile.gettempdir()))
                h[key] = "typo"
                cfg = {"harvester": h, "categories": {"python": cats()}}
            elif level == "local_llm":
                h = base_cfg(Path(tempfile.gettempdir()))
                h["local_llm"] = {**h["local_llm"], key: "typo"}
                cfg = {"harvester": h, "categories": {"python": cats()}}
            else:
                entry = cats()
                entry[key] = "typo"
                cfg = {"harvester": base_cfg(Path(tempfile.gettempdir())),
                       "categories": {"python": entry}}
            try:
                gh.validate_config(cfg)
                bad.append(f"{level}/{label}: ACCEPTED (no error)")
            except gh.ConfigError as exc:
                msg = str(exc)
                if label == "long-str":
                    # a 300-char key is TRUNCATED by the 100-char cap on the
                    # listed keys (pre-existing policy, same as values)
                    if not ("truncated" in msg and len(msg) < 600):
                        bad.append(f"{level}/{label}: ConfigError but not bounded/truncated "
                                   f"(len={len(msg)}, has_marker={'truncated' in msg})")
                elif repr(key) not in msg:
                    bad.append(f"{level}/{label}: ConfigError but repr({key!r})={repr(key)!r} not in msg")
                if len(msg) > 6000:
                    bad.append(f"{level}/{label}: message not bounded ({len(msg)})")
            except Exception as exc:
                bad.append(f"{level}/{label}: WRONG EXC {type(exc).__name__}: {exc}")
    check("F1: every key shape x 4 levels -> ConfigError naming the key (no TypeError)",
          not bad, "; ".join(bad[:8]) + (f" (+{len(bad)-8} more)" if len(bad) > 8 else ""))


def f1_yaml_shapes():
    section("(A2) F1 — the SAME shapes through the REAL YAML loader (PyYAML)")
    tmp = Path(tempfile.mkdtemp(prefix="r11_i2_yaml_"))
    h = base_cfg(tmp)
    docs = {
        "bool key `no:`": "no: oops\n",
        "int key `1:`": "1: oops\n",
        "null key `~:`": "~: oops\n",
        "complex key `? [1,2]`": "? [1, 2]\n: oops\n",
        "binary key `!!binary`": '!!binary "aGk="\n: oops\n',
        "multiline key": '? "a\\nb"\n: oops\n',
        "bool-ish key `on:`": "on: oops\n",
    }
    bad = []
    unreachable = []
    for n, (label, doc) in enumerate(docs.items()):
        p = tmp / ("doc%02d.yaml" % n)
        p.write_text(doc + pyyaml.safe_dump({"harvester": h, "categories": {"python": cats()}}),
                     encoding="utf-8")
        try:
            parsed = pyyaml.safe_load(p.read_text(encoding="utf-8"))
        except Exception as exc:
            # the LOADER itself rejects the document -> the key can never
            # reach the validator -> not a validator-surface defect
            unreachable.append(f"{label}: loader rejects the document ({type(exc).__name__})")
            continue
        try:
            gh.validate_config(parsed)
            bad.append(f"{label}: ACCEPTED (parsed keys={list(parsed)[:3]!r})")
        except gh.ConfigError as exc:
            msg = str(exc)
            if len(msg) > 6000:
                bad.append(f"{label}: message not bounded ({len(msg)})")
        except Exception as exc:
            bad.append(f"{label}: WRONG EXC {type(exc).__name__}: {exc}")
    check("F1: YAML-level key shapes -> ConfigError (never TypeError)", not bad, "; ".join(bad))
    print("     loader-rejected (unreachable at the validator):", unreachable)

    # what does the loader actually produce for the exotic ones?
    for label, doc in docs.items():
        try:
            parsed = pyyaml.safe_load(doc + "x: 1\n")
            keys = [k for k in parsed if k != "x"]
            print("     loader: %-28s -> %r" % (label, keys))
        except Exception as exc:
            print("     loader: %-28s -> parse error %s: %s" % (label, type(exc).__name__, exc))


def f1_distinct_reprs():
    section("(A3) F1 — distinct reprs for colliding key shapes")
    h = base_cfg(Path(tempfile.gettempdir()))
    cfg = {"harvester": h, "categories": {"python": cats()}}
    cfg[42] = "a"
    cfg["42"] = "b"
    cfg[True] = "c"
    cfg[False] = "d"
    try:
        gh.validate_config(cfg)
        check("F1: colliding key reprs (42 / '42' / True / False)", False, "ACCEPTED")
        return
    except gh.ConfigError as exc:
        msg = str(exc)
    missing = [r for r in ("42", "'42'", "True", "False") if r not in msg]
    check("F1: colliding key reprs are listed DISTINCTLY (42 vs '42' vs True vs False)",
          not missing, f"missing={missing} :: {msg.splitlines()[-1][:160]}")
    # a quoted string key must not be confusable with the int key
    check("F1: int key 42 and string key '42' are distinguishable in the message",
          "42" in msg and "'42'" in msg, msg.splitlines()[-1][:160])


def f1_caps():
    section("(A4) F1 — bounded-message discipline (key repr vs value repr, 30-item cap)")
    tmp = Path(tempfile.gettempdir())
    h = base_cfg(tmp)

    # long VALUE repr
    cfg = {"harvester": h, "categories": {"python": cats(seq_len="Z" * 5000)}}
    try:
        gh.validate_config(cfg)
        check("F1: 5000-char VALUE bounded", False, "ACCEPTED")
    except gh.ConfigError as exc:
        m = str(exc)
        check("F1: 5000-char VALUE bounded to a 100-char repr + marker",
              len(m) < 600 and "truncated" in m, f"len={len(m)}")

    # long KEY repr
    cfg = {"harvester": h, "categories": {"python": cats()}, "K" * 300: 1}
    try:
        gh.validate_config(cfg)
        check("F1: 300-char KEY bounded", False, "ACCEPTED")
    except gh.ConfigError as exc:
        m = str(exc)
        check("F1: 300-char KEY bounded (key repr goes through the same cap)",
              len(m) < 600 and "truncated" in m, f"len={len(m)}")

    # 40 unknown keys at ONE level -> ONE violation whose key list is
    # truncated by the 100-char cap (pre-existing bounded-message policy)
    cfg = {"harvester": h, "categories": {"python": cats()}}
    for i in range(40):
        cfg[f"unknown_{i:02d}"] = i
    try:
        gh.validate_config(cfg)
        check("F1: 40 unknown keys -> bounded message", False, "ACCEPTED")
    except gh.ConfigError as exc:
        m = str(exc)
        bullets = [ln for ln in m.split("\n") if ln.startswith("  - ")]
        check("F1: 40 unknown keys at one level -> ONE bounded violation "
              "(key list truncated by the 100-char cap)",
              len(m) < 600 and len(bullets) == 1 and "truncated" in m,
              f"len={len(m)} bullets={len(bullets)}")

    # >30 DISTINCT violations -> the 30-item cap + the suppression count
    cfg = {"harvester": h, "categories": {}}
    for i in range(40):
        cfg["categories"][f"cat{i:02d}"] = {"search_query": "q", "modality": "code",
                                             f"bogus{i:02d}": 1}
    try:
        gh.validate_config(cfg)
        check("F1: 40 category-level violations -> 30-item cap + suppression count", False,
              "ACCEPTED")
    except gh.ConfigError as exc:
        m = str(exc)
        bullets = [ln for ln in m.split("\n") if ln.startswith("  - ")]
        ok = (len(bullets) == 31 and "more violations suppressed" in m
              and "(+10 more violations suppressed" in m and len(m) < 6000)
        check("F1: 40 category-level violations -> 30-item cap + suppression count", ok,
              f"len={len(m)} bullets={len(bullets)} "
              f"suppression_line={[b for b in bullets if 'suppressed' in b]}")


def f1_single_line():
    section("(A5) F1 — the 'single bounded line' contract (no raw newline injection)")
    tmp = Path(tempfile.gettempdir())
    h = base_cfg(tmp)
    for label, key in (("newline-str", "a\nb"), ("newline+bullets", "x\n  - fake violation\n"),
                       ("cr", "a\rb"), ("tab", "a\tb")):
        cfg = {"harvester": h, "categories": {"python": cats()}, key: 1}
        try:
            gh.validate_config(cfg)
            check(f"F1: embedded-{label} key stays one bounded line", False, "ACCEPTED")
            continue
        except gh.ConfigError as exc:
            m = str(exc)
        except Exception as exc:
            check(f"F1: embedded-{label} key stays one bounded line", False,
                  f"WRONG EXC {type(exc).__name__}: {exc}")
            continue
        lines = m.split("\n")
        # the unknown-key bullet must be exactly one physical line and the
        # key must appear in ESCAPED (repr) form, never raw
        bullet = [ln for ln in lines if "unknown top-level key(s)" in ln]
        ok = len(bullet) == 1 and repr(key) in bullet[0] and "\r" not in bullet[0]
        check(f"F1: embedded-{label} key stays one bounded line (escaped, not injected)",
              ok, f"bullets={bullet}"[:220])


def f1_run_level():
    section("(A6) F1 — the run()-level escape (real YAML file, hermetic doubles)")
    tmp = Path(tempfile.mkdtemp(prefix="r11_i2_run_"))
    items = [_DS("org/a", "sha1", "2026-01-01", card_data=_Card("mit"))]
    with mock.patch.object(gh, "HfApi", lambda: _API(items)), \
         mock.patch.object(gh, "hf_load_dataset",
                           lambda ds_id, split="train", streaming=True: iter([])), \
         mock.patch.object(gh, "ask_gemma_schema_map", lambda **kw: dict(QA_MAP)):
        # (i) top-level `no:` bool key
        cfg = {"harvester": base_cfg(tmp), "categories": {"python": cats()}}
        p = tmp / "boolkey.yaml"
        p.write_text("no: oops\n" + pyyaml.safe_dump(cfg), encoding="utf-8")
        try:
            gh.run(["--config", str(p)])
            check("F1: run() with a YAML-1.1 bool key -> ConfigError", False, "ACCEPTED (ran)")
        except gh.ConfigError as exc:
            check("F1: run() with a YAML-1.1 bool key -> ConfigError (no raw TypeError)",
                  "unknown top-level key(s): False" in str(exc), str(exc)[:160])
        except Exception as exc:
            check("F1: run() with a YAML-1.1 bool key -> ConfigError (no raw TypeError)", False,
                  f"WRONG EXC {type(exc).__name__}: {exc}")
        # (ii) pathological CATEGORY key
        cfg2 = {"harvester": base_cfg(tmp), "categories": {"python": cats()}}
        p2 = tmp / "catkey.yaml"
        p2.write_text(pyyaml.safe_dump(cfg2) + '"a\\nb": oops\n', encoding="utf-8")
        # put the weird key INSIDE the python category
        p2.write_text(
            pyyaml.safe_dump({"harvester": base_cfg(tmp),
                              "categories": {"python": {"search_query": "q", "modality": "code"}}})
            + "", encoding="utf-8")
        raw = (f"harvester:\n"
               f"  top_k: 20\n  max_samples_per_dataset: 50\n  eval_holdout_ratio: 0.25\n"
               f"  output_dir: {tmp / 'out'}\n  state_db: {tmp / 's.db'}\n"
               f"  license_missing_policy: allow\n  license_allowlist: [mit]\n"
               f"  local_llm:\n    model: m\n    base_url: http://127.0.0.1:1/v1\n    api_key: k\n"
               f"categories:\n  python:\n    search_query: q\n    modality: code\n"
               f"    ? \"a\\nb\"\n    : oops\n")
        p2.write_text(raw, encoding="utf-8")
        try:
            gh.run(["--config", str(p2)])
            check("F1: run() with a pathological CATEGORY key -> ConfigError", False, "ACCEPTED (ran)")
        except gh.ConfigError as exc:
            check("F1: run() with a pathological CATEGORY key -> ConfigError",
                  "unknown 'categories.python' key(s)" in str(exc), str(exc)[:200])
        except Exception as exc:
            check("F1: run() with a pathological CATEGORY key -> ConfigError", False,
                  f"WRONG EXC {type(exc).__name__}: {exc}")
        # (iii) no state-DB file, no manifest written (the failure precedes any work)
        dbfile = tmp / "s.db"
        check("F1: the config failure precedes any state-DB / manifest work",
              not dbfile.exists() and not (tmp / "out").exists(),
              f"db_exists={dbfile.exists()}")


# =========================================================== (B) F2 matrix
def f2_unit_matrix():
    section("(B) F2 — _apply_verifier_strategies: reset-first table hygiene")
    snap = import_time_snapshot()
    print("     fresh-process import-time snapshot:", json.dumps(snap))
    gh.FRESHNESS_STRATEGIES.clear()
    gh.FRESHNESS_STRATEGIES.update(snap)

    bad = []

    # 1. a verifier-less apply leaves the table EXACTLY at the snapshot
    gh._apply_verifier_strategies({"python": cats()})
    if dict(gh.FRESHNESS_STRATEGIES) != snap:
        bad.append(f"verifier-less apply != snapshot: {gh.FRESHNESS_STRATEGIES}")
    # 2. a category REMOVED from the config loses its stale entry
    gh._apply_verifier_strategies({"physics": cats(modality="science_qa", verifier="python_ast_exec")})
    if gh.FRESHNESS_STRATEGIES.get("physics") != "python_ast":
        bad.append(f"physics not wired: {gh.FRESHNESS_STRATEGIES}")
    gh._apply_verifier_strategies({"python": cats()})
    if "physics" in gh.FRESHNESS_STRATEGIES:
        bad.append(f"stale physics entry survived: {gh.FRESHNESS_STRATEGIES}")
    if dict(gh.FRESHNESS_STRATEGIES) != snap:
        bad.append(f"table != snapshot after removal: {gh.FRESHNESS_STRATEGIES}")
    # 3. a default-table category overridden then restored
    gh._apply_verifier_strategies({"java": cats(verifier="sympy_symbolic")})
    if gh.FRESHNESS_STRATEGIES.get("java") != "passthrough":
        bad.append(f"java not overridden: {gh.FRESHNESS_STRATEGIES}")
    gh._apply_verifier_strategies({"python": cats()})
    if gh.FRESHNESS_STRATEGIES.get("java") != "java_external":
        bad.append(f"java not restored: {gh.FRESHNESS_STRATEGIES}")
    if dict(gh.FRESHNESS_STRATEGIES) != snap:
        bad.append(f"table != snapshot after java restore: {gh.FRESHNESS_STRATEGIES}")
    # 4. ORDER: same keys, same values, same order (byte-equal to the snapshot)
    if list(gh.FRESHNESS_STRATEGIES.items()) != list(snap.items()):
        bad.append(f"order differs from the snapshot: {list(gh.FRESHNESS_STRATEGIES.items())}")
    # 5. the snapshot constant itself was never mutated
    if gh._FRESHNESS_STRATEGY_DEFAULTS != snap:
        bad.append(f"snapshot constant mutated: {gh._FRESHNESS_STRATEGY_DEFAULTS}")
    # 6. an empty config leaves the table at the snapshot
    gh._apply_verifier_strategies({})
    if dict(gh.FRESHNESS_STRATEGIES) != snap:
        bad.append(f"empty apply != snapshot: {gh.FRESHNESS_STRATEGIES}")

    check("F2: reset-first table hygiene matrix (removed / restored / reordered / snapshot)",
          not bad, "; ".join(bad))
    check("F2: the import-time snapshot constant is never mutated by an apply",
          gh._FRESHNESS_STRATEGY_DEFAULTS == snap, json.dumps(gh._FRESHNESS_STRATEGY_DEFAULTS))


def f2_run_matrix():
    section("(B2) F2 — the same matrix through the REAL run() path")
    tmp = Path(tempfile.mkdtemp(prefix="r11_i2_f2run_"))
    items = [_DS("org/a", "sha1", "2026-01-01", card_data=_Card("mit"))]
    snap = import_time_snapshot()
    bad = []
    with mock.patch.object(gh, "HfApi", lambda: _API(items)), \
         mock.patch.object(gh, "hf_load_dataset",
                           lambda ds_id, split="train", streaming=True: iter([])), \
         mock.patch.object(gh, "ask_gemma_schema_map", lambda **kw: dict(QA_MAP)):
        h = base_cfg(tmp)
        p_wired = write_cfg(tmp, {"physics": cats(modality="science_qa", verifier="python_ast_exec"),
                                   "java": cats(verifier="sympy_symbolic")},
                            harvester=h, name="wired.yaml")
        p_plain = write_cfg(tmp, {"python": cats()}, harvester=h, name="plain.yaml")
        p_renamed = write_cfg(tmp, {"chem": cats(modality="science_qa", verifier="java_static")},
                              harvester=h, name="renamed.yaml")
        p_added = write_cfg(tmp, {"python": cats(), "chem": cats(verifier="factual_qa")},
                             harvester=h, name="added.yaml")

        gh.run(["--config", p_wired])
        if gh.FRESHNESS_STRATEGIES.get("physics") != "python_ast":
            bad.append(f"wired run: physics={gh.FRESHNESS_STRATEGIES.get('physics')}")
        if gh.FRESHNESS_STRATEGIES.get("java") != "passthrough":
            bad.append(f"wired run: java={gh.FRESHNESS_STRATEGIES.get('java')}")

        gh.run(["--config", p_plain])          # physics + java REMOVED from the config
        if dict(gh.FRESHNESS_STRATEGIES) != snap:
            bad.append(f"verifier-less run != snapshot: {gh.FRESHNESS_STRATEGIES}")
        if "physics" in gh.FRESHNESS_STRATEGIES:
            bad.append(f"stale physics survived a verifier-less run: {gh.FRESHNESS_STRATEGIES}")

        gh.run(["--config", p_renamed])        # category RENAMED
        if dict(gh.FRESHNESS_STRATEGIES) != dict(snap, chem="java_external"):
            bad.append(f"renamed run: {gh.FRESHNESS_STRATEGIES}")

        gh.run(["--config", p_added])          # category ADDED
        if dict(gh.FRESHNESS_STRATEGIES) != dict(snap, chem="passthrough"):
            bad.append(f"added run: {gh.FRESHNESS_STRATEGIES}")

        gh.run(["--config", p_plain])          # back to plain
        if dict(gh.FRESHNESS_STRATEGIES) != snap:
            bad.append(f"final plain run != snapshot: {gh.FRESHNESS_STRATEGIES}")

    check("F2: run()-level sequence matrix (wired / verifier-less / removed / renamed / added)",
          not bad, "; ".join(bad))


def f2_interleaved():
    section("(B3) F2 — interleaving two DIFFERENT configs in one process")
    tmp = Path(tempfile.mkdtemp(prefix="r11_i2_inter_"))
    items = [_DS("org/a", "sha1", "2026-01-01", card_data=_Card("mit"))]
    bad = []
    with mock.patch.object(gh, "HfApi", lambda: _API(items)), \
         mock.patch.object(gh, "hf_load_dataset",
                           lambda ds_id, split="train", streaming=True: iter([])), \
         mock.patch.object(gh, "ask_gemma_schema_map", lambda **kw: dict(QA_MAP)):
        h = base_cfg(tmp)
        # A overrides a DEFAULT-table category (power_systems) to a NON-default
        # strategy; B overrides a different default-table category (python).
        # A leak would show up as power_systems staying 'passthrough' after B
        # (or python staying 'passthrough' after A).
        a = write_cfg(tmp, {"power_systems": cats(verifier="sympy_symbolic")}, harvester=h, name="a.yaml")
        b = write_cfg(tmp, {"python": cats(verifier="factual_qa")}, harvester=h, name="b.yaml")
        for i in range(3):
            gh.run(["--config", a])
            if gh.FRESHNESS_STRATEGIES.get("power_systems") != "passthrough":
                bad.append(f"iter{i} A: power_systems={gh.FRESHNESS_STRATEGIES.get('power_systems')}")
            if gh.FRESHNESS_STRATEGIES.get("python") != "python_ast":
                bad.append(f"iter{i} A: python leaked from B: {gh.FRESHNESS_STRATEGIES}")
            gh.run(["--config", b])
            if gh.FRESHNESS_STRATEGIES.get("python") != "passthrough":
                bad.append(f"iter{i} B: python={gh.FRESHNESS_STRATEGIES.get('python')}")
            if gh.FRESHNESS_STRATEGIES.get("power_systems") != "python_ast":
                bad.append(f"iter{i} B: power_systems leaked from A: {gh.FRESHNESS_STRATEGIES}")
    check("F2: interleaved A/B configs never leak a strategy into each other",
          not bad, "; ".join(bad))


def f2_check_freshness_lookup():
    section("(B4) F2 — check_freshness lookup for a category that is NOT in the table")
    bad = []
    gh.FRESHNESS_STRATEGIES.clear()
    gh.FRESHNESS_STRATEGIES.update(import_time_snapshot())
    rec = {"full_code": "import numpy as np\nx = np.bool\n"}
    try:
        out = gh.check_freshness(rec, "totally_unknown_category")
        if out != (True, []):
            bad.append(f"unknown category -> {out!r} (want (True, []))")
    except Exception as exc:
        bad.append(f"unknown category raised {type(exc).__name__}: {exc}")
    # a category that WAS wired and then unwired
    gh._apply_verifier_strategies({"physics": cats(modality="science_qa", verifier="python_ast_exec")})
    gh._apply_verifier_strategies({"python": cats()})
    try:
        out = gh.check_freshness(rec, "physics")
        if out != (True, []):
            bad.append(f"unwired physics -> {out!r} (want (True, []) passthrough)")
    except Exception as exc:
        bad.append(f"unwired physics raised {type(exc).__name__}: {exc}")
    # the python AST strategy is still live for a default-table category
    try:
        out = gh.check_freshness(rec, "python")
        if out[0] is not False:
            bad.append(f"python default strategy not live: {out!r}")
    except Exception as exc:
        bad.append(f"python raised {type(exc).__name__}: {exc}")
    check("F2: check_freshness(.get(cat,'passthrough')) is the documented default after a reset",
          not bad, "; ".join(bad))
    print("     lookup path:", gh.FRESHNESS_STRATEGIES.get("totally_unknown_category", "passthrough"))


def f2_revise_uses_wired_table():
    section("(B5) F2 — --revise re-audits through the SAME wired table")
    tmp = Path(tempfile.mkdtemp(prefix="r11_i2_rev_"))
    items = [_DS("org/a", "sha1", "2026-01-01", card_data=_Card("mit"))]
    bad = []
    with mock.patch.object(gh, "HfApi", lambda: _API(items)), \
         mock.patch.object(gh, "hf_load_dataset",
                           lambda ds_id, split="train", streaming=True: iter([])), \
         mock.patch.object(gh, "ask_gemma_schema_map", lambda **kw: dict(QA_MAP)):
        h = base_cfg(tmp)
        p = write_cfg(tmp, {"python": cats(verifier="python_ast_exec")}, harvester=h, name="r.yaml")
        rc = gh.run(["--config", str(p), "--revise"])
        if gh.FRESHNESS_STRATEGIES.get("python") != "python_ast":
            bad.append(f"revise did not wire python: {gh.FRESHNESS_STRATEGIES}")
        print("     revise exit code:", rc, " table:", gh.FRESHNESS_STRATEGIES)
        # a revise run under passthrough must NOT quarantine
        p2 = write_cfg(tmp, {"python": cats(verifier="sympy_symbolic")}, harvester=h, name="r2.yaml")
        gh.run(["--config", str(p2), "--revise"])
        if gh.FRESHNESS_STRATEGIES.get("python") != "passthrough":
            bad.append(f"revise passthrough not wired: {gh.FRESHNESS_STRATEGIES}")
    check("F2: --revise uses the same reset+wire table as the harvest path",
          not bad, "; ".join(bad))


# =========================================================== (C) adjacency
def adjacent_surface():
    section("(C) ADJACENT SURFACE — a non-string CATEGORY NAME (coder's new observation)")
    tmp = Path(tempfile.mkdtemp(prefix="r11_i2_adj_"))
    h = base_cfg(tmp)
    cfg = {"harvester": h, "categories": {42: cats()}}
    try:
        gh.validate_config(cfg)
        print("     validator ACCEPTS a non-string category NAME (no type check on the name)")
    except gh.ConfigError as exc:
        print("     validator REJECTS a non-string category NAME:", str(exc)[:140])
    # the run()-level `', '.join(categories)` join
    p = tmp / "catname.yaml"
    p.write_text(pyyaml.safe_dump(cfg), encoding="utf-8")
    try:
        gh.run(["--config", str(p), "--category", "nope"])
        print("     run(--category unknown) with a non-string category NAME: no error")
    except gh.ConfigError as exc:
        print("     run(--category unknown): ConfigError:", str(exc)[:140])
    except Exception as exc:
        print("     run(--category unknown) with a non-string category NAME: %s: %s"
              % (type(exc).__name__, exc))
    # is the offending line pre-existing at 053c96b?
    base = subprocess.run(["git", "show", "053c96b:gemma_dataset_harvester.py"],
                          cwd=REPO, capture_output=True, check=True).stdout.decode("utf-8")
    check("ADJACENT: the `', '.join(categories)` line is byte-identical at 053c96b (pre-existing)",
          "(available: {', '.join(categories)})" in base,
          "pre-existing at base -> backlog, not an R-11 regression")


def main():
    f1_key_shapes()
    f1_yaml_shapes()
    f1_distinct_reprs()
    f1_caps()
    f1_single_line()
    f1_run_level()
    f2_unit_matrix()
    f2_run_matrix()
    f2_interleaved()
    f2_check_freshness_lookup()
    f2_revise_uses_wired_table()
    adjacent_surface()

    section("SUMMARY")
    npass = sum(1 for _, ok, _ in RESULTS if ok)
    nfail = sum(1 for _, ok, _ in RESULTS if not ok)
    print(f"TOTAL: {npass} passed, {nfail} failed")
    for name, ok, detail in RESULTS:
        if not ok:
            print("  FAILED:", name, "::", detail[:300])
    return 0 if nfail == 0 else 1


if __name__ == "__main__":
    sys.exit(main())
