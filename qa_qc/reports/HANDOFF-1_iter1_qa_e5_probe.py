"""QAQC HANDOFF-1 iter1 — E5 probe (OFFLINE): invalid discovery configs must
fail loudly BEFORE any work, with bounded, exact-path bulleted ConfigErrors;
a valid one is accepted; run()-level wiring rejects bad files pre-lock and
rejects --revise + --discovery-config.

Usage: python HANDOFF-1_iter1_qa_e5_probe.py
"""
import json
import sys
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
import gemma_dataset_harvester as gh  # noqa: E402

results = []


def check(name, fn):
    try:
        payload = fn()
        results.append({"check": name, "ok": True, **payload})
        print(f"OK   {name}: {json.dumps(payload, default=str)[:300]}")
    except AssertionError as exc:
        results.append({"check": name, "ok": False, "error": str(exc)})
        print(f"FAIL {name}: {exc}")
    except Exception as exc:  # noqa: BLE001
        results.append({"check": name, "ok": False, "error": f"{type(exc).__name__}: {exc}"})
        print(f"ERR  {name}: {type(exc).__name__}: {exc}")


def expect_config_error(cfg, needle, allowed=None, label=""):
    def fn():
        try:
            gh.validate_discovery_config(cfg, allowed_categories=allowed)
        except gh.ConfigError as exc:
            msg = str(exc)
            assert needle in msg, f"missing path {needle!r} in:\n{msg}"
            assert msg.startswith("invalid discovery config structure:\n  - "), msg[:80]
            assert "\n  - " in msg, "not bulleted"
            assert len(msg) < 4000, f"unbounded message: {len(msg)} chars"
            return {"error_head": msg.splitlines()[0], "has_path": needle in msg,
                    "msg_len": len(msg)}
        raise AssertionError(f"no ConfigError raised ({label}); got acceptance")
    return fn


ALLOWED = ["physics", "chemistry"]

check("root not a mapping", expect_config_error([1, 2], "must be a mapping", label="root list"))
check("extra top-level key", expect_config_error(
    {"discovery": {"physics": {"modals": ["text"]}}, "bogus": 1},
    "discovery-config top-level", label="extra top key"))
check("discovery empty mapping", expect_config_error(
    {"discovery": {}}, "'discovery' must be a non-empty mapping", label="empty"))
check("rule not a mapping", expect_config_error(
    {"discovery": {"physics": ["text"]}}, "'discovery.physics' must be a non-empty mapping",
    label="rule list"))
check("unknown rule key names path", expect_config_error(
    {"discovery": {"physics": {"modals": ["text"], "bogus": 1}}},
    "'discovery.physics'", label="unknown rule key"))
check("modals not a list", expect_config_error(
    {"discovery": {"physics": {"modals": "text"}}},
    "'discovery.physics.modals' must be a non-empty list", label="modals str"))
check("modals empty list", expect_config_error(
    {"discovery": {"physics": {"modals": []}}},
    "'discovery.physics.modals' must be a non-empty list", label="modals empty"))
check("modals item non-string names index path", expect_config_error(
    {"discovery": {"physics": {"modals": ["text", 42]}}},
    "'discovery.physics.modals[1]' must be a non-empty string", label="modals[1] int"))
check("min_size bad bucket", expect_config_error(
    {"discovery": {"physics": {"min_size": "huge"}}},
    "'discovery.physics.min_size' is not an HF size bucket", label="min_size huge"))
check("min_size bool rejected", expect_config_error(
    {"discovery": {"physics": {"min_size": True}}},
    "'discovery.physics.min_size' must be an HF size bucket string", label="min_size bool"))
check("exclude_variants non-bool", expect_config_error(
    {"discovery": {"physics": {"exclude_variants": "yes"}}},
    "'discovery.physics.exclude_variants' must be a boolean", label="ev str"))
check("unknown category names available list", expect_config_error(
    {"discovery": {"biology": {"modals": ["text"]}}},
    "'discovery.biology' names a category absent from categories.yaml", allowed=ALLOWED,
    label="unknown cat"))


def suppression_cap():
    cfg = {"discovery": {f"cat{i}": {"bogus": i} for i in range(40)}}
    try:
        gh.validate_discovery_config(cfg, allowed_categories=[f"cat{i}" for i in range(40)])
    except gh.ConfigError as exc:
        msg = str(exc)
        assert "(+10 more violations suppressed" in msg, msg[-200:]
        return {"bullets_shown": msg.count("\n  - "), "suppressed_note": "(+10 more violations suppressed" in msg}
    raise AssertionError("no ConfigError for 40 violations")


check("suppression cap at 30 + count", suppression_cap)


def valid_accepted():
    cfg = {"discovery": {"physics": {
        "modals": ["TEXT"], "tasks": ["Text-Generation"],
        "min_size": "1K", "exclude_variants": True,
    }, "chemistry": {"exclude_variants": False}}}
    out = gh.validate_discovery_config(cfg, allowed_categories=ALLOWED)
    assert out == {
        "physics": {"modals": ["text"], "tasks": ["text-generation"],
                    "min_size": "1K<n<10K", "exclude_variants": True},
    }, out
    return {"normalized": out}


check("valid config accepted + normalized", valid_accepted)


def run_level_prework():
    """run() with a bad --discovery-config must fail BEFORE lock/DB/network:
    no output dir, no state db, no lock file may appear."""
    with tempfile.TemporaryDirectory() as td:
        td = Path(td)
        main_cfg = {"harvester": {
            "top_k": 2, "max_samples_per_dataset": 5, "eval_holdout_ratio": 0.25,
            "output_dir": str(td / "out"), "state_db": str(td / "state.db"),
            "local_llm": {"model": "m", "base_url": "http://127.0.0.1:9/v1", "api_key": "k"},
        }, "categories": {"physics": {"search_query": "physics", "modality": "science_qa"}}}
        cfg_path = td / "categories.yaml"
        cfg_path.write_text(json.dumps(main_cfg), encoding="utf-8")
        bad = td / "bad-discovery.yaml"
        bad.write_text(json.dumps({"discovery": {"physics": {"modals": [7]}}}), encoding="utf-8")
        raised = None
        try:
            gh.run(["--config", str(cfg_path), "--discovery-config", str(bad)])
        except Exception as exc:  # noqa: BLE001
            raised = exc
        assert raised is not None, "run() accepted a bad discovery config"
        assert isinstance(raised, gh.ConfigError), f"wrong type: {type(raised).__name__}: {raised}"
        assert "'discovery.physics.modals[0]'" in str(raised), str(raised)[:300]
        artifacts = sorted(p.name for p in td.iterdir())
        assert artifacts == ["bad-discovery.yaml", "categories.yaml"], artifacts
        return {"raised": f"ConfigError: {str(raised).splitlines()[0]}",
                "path_named": "'discovery.physics.modals[0]'" in str(raised),
                "no_side_artifacts": artifacts}


check("run() bad discovery config fails pre-work (no out/db/lock)", run_level_prework)


def run_level_missing_file():
    with tempfile.TemporaryDirectory() as td:
        td = Path(td)
        main_cfg = {"harvester": {
            "top_k": 2, "max_samples_per_dataset": 5, "eval_holdout_ratio": 0.25,
            "output_dir": str(td / "out"), "state_db": str(td / "state.db"),
            "local_llm": {"model": "m", "base_url": "http://127.0.0.1:9/v1", "api_key": "k"},
        }, "categories": {"physics": {"search_query": "physics", "modality": "science_qa"}}}
        cfg_path = td / "categories.yaml"
        cfg_path.write_text(json.dumps(main_cfg), encoding="utf-8")
        raised = None
        try:
            gh.run(["--config", str(cfg_path), "--discovery-config", str(td / "nope.yaml")])
        except Exception as exc:  # noqa: BLE001
            raised = exc
        assert raised is not None and "could not be read" in str(raised), repr(raised)
        return {"raised": str(raised)[:120]}


check("run() missing discovery file loud", run_level_missing_file)


def run_level_revise_rejects():
    with tempfile.TemporaryDirectory() as td:
        td = Path(td)
        main_cfg = {"harvester": {
            "top_k": 2, "max_samples_per_dataset": 5, "eval_holdout_ratio": 0.25,
            "output_dir": str(td / "out"), "state_db": str(td / "state.db"),
            "local_llm": {"model": "m", "base_url": "http://127.0.0.1:9/v1", "api_key": "k"},
        }, "categories": {"physics": {"search_query": "physics", "modality": "science_qa"}}}
        cfg_path = td / "categories.yaml"
        cfg_path.write_text(json.dumps(main_cfg), encoding="utf-8")
        good = td / "d.yaml"
        good.write_text(json.dumps({"discovery": {"physics": {"modals": ["text"]}}}), encoding="utf-8")
        raised = None
        try:
            gh.run(["--config", str(cfg_path), "--revise", "--discovery-config", str(good)])
        except Exception as exc:  # noqa: BLE001
            raised = exc
        assert raised is not None and "harvest-mode flag" in str(raised), repr(raised)
        return {"raised": str(raised)[:140]}


check("run() --revise + --discovery-config rejected loudly", run_level_revise_rejects)

Path(__file__).with_name("HANDOFF-1_iter1_qa_e5_probe.json").write_text(
    json.dumps(results, indent=2, default=str), encoding="utf-8")
n_ok = sum(1 for r in results if r["ok"])
print(f"E5 PROBE: {n_ok}/{len(results)} checks ok")
sys.exit(0 if n_ok == len(results) else 1)
