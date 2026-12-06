"""KAGGLE-1 iter1 QAQC firsthand evidence script (read-only wrt source/tests).

Runs, against the live working tree:
  1. A3 edge cases of qualified_dataset_key (incl. colon/empty provider).
  2. A4: subprocess module import with an independent sys.meta_path blocker
     for kaggle/kagglehub, plus a static text scan for kaggle imports.
  3. run()-in-effect: a full gh.run() with injected seams and a recording
     subclass of HuggingFaceSource, proving run() -> harvest_category
     (source=None) builds the HF source internally and routes discovery /
     preview+bulk open / license through it by delegation.
  4. Custom-source provider attribution: plan items get provider from
     source.provider (not a hard-coded constant).
Prints PASS/FAIL lines; exit 0 iff all pass.
"""

import json
import os
import subprocess
import sys
import tempfile
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Dict, List, Optional

REPO = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO))

import gemma_dataset_harvester as gh

results: List[str] = []


def check(name: str, ok: bool, detail: str = "") -> None:
    results.append(f"{'PASS' if ok else 'FAIL'}  {name}  {detail}")


# ---------------------------------------------------------------- A3 ------
qk = gh.qualified_dataset_key
check("A3 hf passthrough", qk("huggingface", "microsoft/wiki_text") == "microsoft/wiki_text")
check("A3 hf single-segment passthrough", qk("huggingface", "squad") == "squad")
check("A3 hf passthrough unconditional (colon literal)",
      qk("huggingface", "weird:literal") == "weird:literal")
check("A3 non-hf namespaced", qk("kaggle", "owner/ds") == "kaggle:owner/ds")
check("A3 non-hf distinct from raw", qk("openml", "43551") != "43551")
pairs = [("huggingface", "org/a"), ("huggingface", "org/b"), ("kaggle", "org/a"),
         ("kaggle", "b"), ("openml", "1"), ("zenodo", "rec-1"), ("huggingface", "kaggle-b")]
keys = [qk(p, d) for p, d in pairs]
check("A3 deterministic", all(qk(p, d) == qk(p, d) for p, d in pairs))
check("A3 injective on sample", len(set(keys)) == len(keys), f"keys={keys}")
# Edge cases the qaqc handoff named: colon-in-provider / empty provider.
try:
    v = qk("kaggle:x", "ds")
    check("A3 colon-provider raises", False, f"did NOT raise; returned {v!r}")
except Exception as exc:
    check("A3 colon-provider raises", True, f"raised {type(exc).__name__}")
try:
    v = qk("", "ds")
    check("A3 empty-provider raises", False, f"did NOT raise; returned {v!r}")
except Exception as exc:
    check("A3 empty-provider raises", True, f"raised {type(exc).__name__}")

# ---------------------------------------------------------------- A4 ------
src_text = (REPO / "gemma_dataset_harvester.py").read_text(encoding="utf-8")
bad = [n for n in ("import kaggle", "from kaggle", "import kagglehub", "from kagglehub")
       if n in src_text]
check("A4 no kaggle import text in module", not bad, f"needles={bad}")
check("A4 no kaggle* names in module vars",
      not any(n.split(".")[0].startswith("kaggle") for n in vars(gh)))

blocker_script = r"""
import sys
class _Block:
    def find_spec(self, fullname, path=None, target=None):
        if fullname.split(".")[0].startswith("kaggle"):
            raise ImportError("blocked by QAQC independent blocker: " + fullname)
        return None
sys.meta_path.insert(0, _Block())
for mod in ("kaggle", "kagglehub"):
    try:
        __import__(mod)
    except ImportError:
        pass
    else:
        raise SystemExit(f"blocker failed for {mod}")
sys.path.insert(0, %r)
import gemma_dataset_harvester as gh
assert gh.HuggingFaceSource().provider == "huggingface"
assert gh.qualified_dataset_key("kaggle", "o/d") == "kaggle:o/d"
assert gh.qualified_dataset_key("huggingface", "o/d") == "o/d"
print("QAQC-A4-SUBPROCESS-OK")
""" % str(REPO)

with tempfile.TemporaryDirectory(dir=r"C:\Users\jmc53\AppData\Local\Temp\opencode") as td:
    sp = Path(td) / "block_import.py"
    sp.write_text(blocker_script, encoding="utf-8")
    env = dict(os.environ)
    env.pop("PYTHONPATH", None)
    proc = subprocess.run([sys.executable, str(sp)], capture_output=True, text=True,
                          timeout=180, env=env, cwd=str(REPO))
    check("A4 subprocess import with kaggle blocked (independent blocker)",
          proc.returncode == 0 and "QAQC-A4-SUBPROCESS-OK" in proc.stdout,
          f"rc={proc.returncode} out={proc.stdout.strip()[:120]} err={proc.stderr.strip()[:200]}")

# ------------------------------------------- run()-in-effect (A1) ---------
@dataclass
class _DS:
    id: str
    sha: str
    last_modified: str
    gated: bool = False
    license: Any = None
    card_data: Any = None


@dataclass
class _Card:
    license: Any = "mit"


class _API:
    def __init__(self, items):
        self.items = items

    def list_datasets(self, search=None, sort=None, limit=None, expand=None):
        return self.items if sort == "downloads" else []


QA_MAP = {"accept": True, "reason": "code", "header_col": "prompt",
          "target_col": "solution", "test_col": None, "is_raw_code_file": False}

CODE = 'def f(x):\n    return x'


def run_effect_check() -> None:
    with tempfile.TemporaryDirectory(dir=r"C:\Users\jmc53\AppData\Local\Temp\opencode",
                                     ignore_cleanup_errors=True) as td:
        td = Path(td)
        ds = "org/run-effect-ds"
        cfg = {
            "harvester": {
                "top_k": 5, "max_samples_per_dataset": 50, "eval_holdout_ratio": 0.25,
                "output_dir": str(td / "out"), "state_db": str(td / "state.db"),
                "license_missing_policy": "allow", "license_allowlist": ["mit"],
                "local_llm": {"model": "m", "base_url": "http://127.0.0.1:9/v1",
                              "api_key": "k"},
            },
            "categories": {"python": {"search_query": "q", "modality": "code"}},
        }
        cfg_path = td / "categories.yaml"
        cfg_path.write_text(json.dumps(cfg), encoding="utf-8")

        # Spies on the module globals the HF source delegates to.
        counts = {"fetch": 0, "open": 0, "license": 0}
        real_fetch, real_open, real_lic = (gh.fetch_top_datasets, gh._open_dataset_stream,
                                            gh._extract_dataset_license)

        def spy_fetch(*a, **k):
            counts["fetch"] += 1
            return real_fetch(*a, **k)

        def spy_open(*a, **k):
            counts["open"] += 1
            return real_open(*a, **k)

        def spy_lic(*a, **k):
            counts["license"] += 1
            return real_lic(*a, **k)

        gh.fetch_top_datasets = spy_fetch
        gh._open_dataset_stream = spy_open
        gh._extract_dataset_license = spy_lic
        gh.HfApi = lambda: _API([_DS(ds, "sha1", "2026-01-01", card_data=_Card())])
        gh.hf_load_dataset = lambda *a, **k: iter([{"prompt": "p", "solution": CODE}])
        gh.ask_gemma_schema_map = lambda **k: dict(QA_MAP)

        built: List[Any] = []
        real_cls = gh.HuggingFaceSource

        class RecordingSource(real_cls):
            def __init__(self, *a, **k):
                built.append((a, k))
                super().__init__(*a, **k)

        gh.HuggingFaceSource = RecordingSource
        try:
            rc = gh.run(["--config", str(cfg_path)])
        finally:
            gh.HuggingFaceSource = real_cls
            gh.fetch_top_datasets = real_fetch
            gh._open_dataset_stream = real_open
            gh._extract_dataset_license = real_lic

        check("run() builds a HuggingFaceSource inside harvest_category (source=None default)",
              len(built) == 1 and built[0][1].get("api") is not None,
              f"constructions={len(built)} kwargs={built[0][1] if built else None}")
        check("run() path routes discovery/open(x2)/license through the source",
              counts == {"fetch": 1, "open": 2, "license": 1}, f"counts={counts} rc={rc}")
        row = None
        import sqlite3
        con = sqlite3.connect(str(td / "state.db"))
        try:
            row = con.execute(
                "SELECT dataset_id, status FROM harvested_datasets WHERE dataset_id = ?",
                (ds,)).fetchall()
            prefixed = con.execute(
                "SELECT COUNT(*) FROM harvested_datasets WHERE dataset_id LIKE 'huggingface:%'"
            ).fetchone()[0]
        finally:
            con.close()
        check("run() state row keyed by raw HF id, none prefixed",
              row and row[0][1] == "HARVESTED" and prefixed == 0, f"row={row} prefixed={prefixed}")


run_effect_check()


# ------------------------- custom-source provider attribution -------------
def custom_provider_check() -> None:
    with tempfile.TemporaryDirectory(dir=r"C:\Users\jmc53\AppData\Local\Temp\opencode",
                                     ignore_cleanup_errors=True) as td:
        td = Path(td)
        ds = "kaggle-local/points"

        @dataclass
        class _Info:
            id: str
            sha: Optional[str]
            last_modified: str
            gated: bool = False

        class _CustomSource:
            provider = "kaggle"

            def discover(self, search_query, top_k, errors_out=None, workers=None):
                return [("downloads", _Info(ds, "ksha", "2026-02-02"))]

            def open_stream(self, ds_id, split="train", config=None, revision=None,
                            pin_report=None):
                if pin_report is not None:
                    pin_report["pinned"] = revision is not None
                return iter([{"prompt": "p", "solution": CODE}]), split, config

            def extract_license(self, ds_info):
                return "mit"

        seen: List[Any] = []
        real_item = gh._HarvestPlanItem

        class SpyItem(real_item):
            def __init__(self, *a, **k):
                seen.append(k.get("provider"))
                super().__init__(*a, **k)

        cfg = {
            "top_k": 5, "max_samples_per_dataset": 50, "eval_holdout_ratio": 0.25,
            "output_dir": str(td / "out"),
            "local_llm": {"model": "m", "base_url": "http://127.0.0.1:9/v1", "api_key": "k"},
        }
        gh.ask_gemma_schema_map = lambda **k: dict(QA_MAP)
        gh._HarvestPlanItem = SpyItem
        try:
            db = gh.HarvesterStateDB(str(td / "state.db"))
            summary = gh.harvest_category(
                "python", {"search_query": "q", "modality": "code"}, cfg,
                object(), db, dataset_loader=lambda *a, **k: iter([]),
                source=_CustomSource(),
            )
        finally:
            gh._HarvestPlanItem = real_item
            try:
                db.close()
            except Exception:
                pass
        check("plan-item provider comes from source.provider (custom source => 'kaggle')",
              seen and all(p == "kaggle" for p in seen) and summary["datasets_harvested"] == 1,
              f"providers={seen} harvested={summary['datasets_harvested']}")


custom_provider_check()

print("\n".join(results))
print("OVERALL:", "PASS" if all(r.startswith("PASS") for r in results) else "FAIL")
sys.exit(0 if all(r.startswith("PASS") for r in results) else 1)
