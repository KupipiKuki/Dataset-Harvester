"""R-11 iteration-1 QAQC — third adversarial pass: R-9 crash-class surfaces
after the strict validator, and the exotic-key TypeError's blast radius
through run().
"""
import json
import sys
import tempfile
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO))

import gemma_dataset_harvester as gh  # noqa: E402

RESULTS = []


def check(name, ok, detail=""):
    RESULTS.append((name, bool(ok), detail))
    print(f"[{'PASS' if ok else 'FAIL'}] {name}" + (f" :: {detail}" if detail else ""))


def section(t):
    print("\n" + "=" * 78)
    print(t)
    print("=" * 78)


def base_cfg(tmp):
    return {"top_k": 20, "max_samples_per_dataset": 50, "eval_holdout_ratio": 0.25,
            "output_dir": str(tmp / "out"), "state_db": str(tmp / "state.db"),
            "license_missing_policy": "allow", "license_allowlist": ["mit"],
            "local_llm": {"model": "m", "base_url": "http://127.0.0.1:1/v1", "api_key": "k"}}


def write_cfg(tmp, categories, harvester=None, name="categories.yaml"):
    cfg = {"harvester": harvester if harvester is not None else base_cfg(tmp),
           "categories": categories}
    p = tmp / name
    p.write_text(json.dumps(cfg), encoding="utf-8")
    return str(p)


def main():
    section("R-9 crash-class surfaces after the R-11 strict validator")
    tmp = Path(tempfile.mkdtemp(prefix="r11_r9_"))

    # 1. missing PyYAML -> RuntimeError (not AttributeError)
    saved_yaml = gh.yaml
    try:
        gh.yaml = None
        try:
            gh.run(["--config", str(write_cfg(tmp, {"python": {"search_query": "q",
                                                               "modality": "code"}},
                                            name="ok.yaml"))])
            check("missing PyYAML -> RuntimeError", False, "no error")
        except RuntimeError as exc:
            check("missing PyYAML -> RuntimeError", "PyYAML" in str(exc), str(exc)[:120])
        except Exception as exc:
            check("missing PyYAML -> RuntimeError", False, f"{type(exc).__name__}: {exc}")
    finally:
        gh.yaml = saved_yaml

    # 2. unknown --category fails BEFORE any state-DB / Hub work
    calls = {"hfapi": 0}

    class _Spy:
        def __init__(self):
            pass

    gh.HfApi = lambda: (calls.__setitem__("hfapi", calls["hfapi"] + 1), _Spy())[1]
    p = write_cfg(tmp, {"python": {"search_query": "q", "modality": "code"}}, name="cat.yaml")
    try:
        gh.run(["--config", p, "--category", "nope"])
        check("unknown --category -> ValueError before any work", False, "no error")
    except ValueError as exc:
        check("unknown --category -> ValueError before any work",
              "Unknown category" in str(exc) and calls["hfapi"] == 0,
              f"{str(exc)[:100]} hfapi_calls={calls['hfapi']}")
    except Exception as exc:
        check("unknown --category -> ValueError before any work", False,
              f"{type(exc).__name__}: {exc}")

    # 3. blast radius of the exotic-key TypeError through run()
    p2 = tmp / "intkey.yaml"
    p2.write_text(
        "harvester:\n"
        "  top_k: 20\n"
        "  max_samples_per_dataset: 50\n"
        "  eval_holdout_ratio: 0.25\n"
        "  output_dir: out\n"
        "  state_db: s.db\n"
        "  license_missing_policy: allow\n"
        "  license_allowlist: [mit]\n"
        "  local_llm: {model: m, base_url: u, api_key: k}\n"
        "categories:\n"
        "  python: {search_query: q, modality: code}\n"
        "1: x\n", encoding="utf-8")
    try:
        gh.run(["--config", str(p2)])
        check("run() with a non-string top-level key -> ConfigError (not a raw crash)",
              False, "no error")
    except gh.ConfigError as exc:
        check("run() with a non-string top-level key -> ConfigError (not a raw crash)", True,
              str(exc)[:120])
    except Exception as exc:
        check("run() with a non-string top-level key -> ConfigError (not a raw crash)", False,
              f"RAW CRASH out of run(): {type(exc).__name__}: {exc}")

    # 4. same for a category-level non-string key
    p3 = tmp / "intcat.yaml"
    p3.write_text(
        "harvester:\n"
        "  top_k: 20\n"
        "  max_samples_per_dataset: 50\n"
        "  eval_holdout_ratio: 0.25\n"
        "  output_dir: out\n"
        "  state_db: s.db\n"
        "  license_missing_policy: allow\n"
        "  license_allowlist: [mit]\n"
        "  local_llm: {model: m, base_url: u, api_key: k}\n"
        "categories:\n"
        "  python: {search_query: q, modality: code, 7: x}\n", encoding="utf-8")
    try:
        gh.run(["--config", str(p3)])
        check("run() with a non-string category key -> ConfigError (not a raw crash)",
              False, "no error")
    except gh.ConfigError:
        check("run() with a non-string category key -> ConfigError (not a raw crash)", True)
    except Exception as exc:
        check("run() with a non-string category key -> ConfigError (not a raw crash)", False,
              f"RAW CRASH out of run(): {type(exc).__name__}: {exc}")

    # 5. same, but through the HARVESTER level
    p4 = tmp / "intharv.yaml"
    p4.write_text(
        "harvester:\n"
        "  top_k: 20\n"
        "  max_samples_per_dataset: 50\n"
        "  eval_holdout_ratio: 0.25\n"
        "  output_dir: out\n"
        "  state_db: s.db\n"
        "  license_missing_policy: allow\n"
        "  license_allowlist: [mit]\n"
        "  local_llm: {model: m, base_url: u, api_key: k}\n"
        "  3: x\n"
        "categories:\n"
        "  python: {search_query: q, modality: code}\n", encoding="utf-8")
    try:
        gh.run(["--config", str(p4)])
        check("run() with a non-string harvester key -> ConfigError (not a raw crash)",
              False, "no error")
    except gh.ConfigError:
        check("run() with a non-string harvester key -> ConfigError (not a raw crash)", True)
    except Exception as exc:
        check("run() with a non-string harvester key -> ConfigError (not a raw crash)", False,
              f"RAW CRASH out of run(): {type(exc).__name__}: {exc}")

    print("\n" + "=" * 78)
    bad = [r for r in RESULTS if not r[1]]
    print(f"SUMMARY: {len(RESULTS) - len(bad)}/{len(RESULTS)} checks passed")
    for name, ok, detail in bad:
        print(f"  FAIL: {name} :: {detail}")
    print("=" * 78)
    return 1 if bad else 0


saved_hfapi = gh.HfApi

if __name__ == "__main__":
    raise SystemExit(main())
