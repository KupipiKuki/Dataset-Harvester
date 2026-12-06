"""QAQC iter2 firsthand non-vacuousness probe for the new test (R1).

Runs an in-process harvest_category exactly like
tests/test_kaggle_source.py::test_plan_items_record_custom_source_provider_during_harvest
but with extra instrumentation, to prove the test is non-vacuous:

  1. the custom (provider="kaggle") source's discover() IS called and the
     EMPTY HF api double's list_datasets() is NEVER called -> discovery is
     routed through the source, so a misrouted HF path would harvest
     nothing and `seen` would be empty (the test's line-388 guard);
  2. summary["datasets_harvested"] == 1 -> a real harvest happened;
  3. every captured plan item's provider == "kaggle" on the UNMUTATED repo.

Read-only wrt the repo: all outputs go under a fresh temp dir; the module
attribute swaps happen in this process only and are restored.
"""
import sys
import tempfile
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Dict, List, Optional

REPO = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO))

import gemma_dataset_harvester as gh
from gemma_dataset_harvester import HarvesterStateDB

QA_MAP: Dict[str, Any] = {
    "accept": True,
    "reason": "instruction/code pairs",
    "header_col": "prompt",
    "target_col": "solution",
    "test_col": None,
    "is_raw_code_file": False,
}
CODE_A = 'def add(a: int, b: int) -> int:\n    """Add."""\n    return a + b'


@dataclass
class _DS:
    id: str
    sha: Optional[str]
    last_modified: str
    gated: bool = False


class _EmptyAPI:
    """HF api double with an EMPTY catalog; records any call."""

    def __init__(self) -> None:
        self.list_calls = 0

    def list_datasets(self, search=None, sort=None, limit=None):
        self.list_calls += 1
        return []


class _CustomSource:
    provider = "kaggle"

    def __init__(self, ds_id: str) -> None:
        self.ds_id = ds_id
        self.discover_calls = 0
        self.open_calls = 0
        self.license_calls = 0

    def discover(self, search_query, top_k, errors_out=None, workers=None):
        self.discover_calls += 1
        return [("downloads", _DS(self.ds_id, "ksha1", "2026-02-02"))]

    def open_stream(self, ds_id, split="train", config=None, revision=None, pin_report=None):
        self.open_calls += 1
        if pin_report is not None:
            pin_report["pinned"] = revision is not None
        rows = [{"prompt": "implement 0", "solution": CODE_A}]
        return iter(rows), split, config

    def extract_license(self, ds_info):
        self.license_calls += 1
        return "mit"


def main() -> int:
    tmp = Path(tempfile.mkdtemp(prefix="dh_kaggle1_iter2_nonvacuous_"))
    ds = "kaggle-local/points"
    api = _EmptyAPI()
    source = _CustomSource(ds)

    seen: List[Any] = []
    real_cls = gh._HarvestPlanItem

    class Spy(real_cls):
        def __init__(self, *args: Any, **kwargs: Any) -> None:
            seen.append(kwargs.get("provider"))
            super().__init__(*args, **kwargs)

    real_ask = gh.ask_gemma_schema_map
    gh.ask_gemma_schema_map = lambda **kwargs: dict(QA_MAP)
    gh._HarvestPlanItem = Spy
    try:
        db = HarvesterStateDB(str(tmp / "state.db"))
        cfg = {
            "top_k": 5,
            "max_samples_per_dataset": 50,
            "eval_holdout_ratio": 0.25,
            "output_dir": str(tmp / "out"),
            "local_llm": {"model": "m", "base_url": "http://127.0.0.1:9/v1", "api_key": "k"},
        }

        def loader(ds_id, split="train", streaming=True):
            return iter([{"prompt": "implement 0", "solution": CODE_A}])

        summary = gh.harvest_category(
            "python",
            {"search_query": "q", "modality": "code"},
            cfg,
            api,
            db,
            dataset_loader=loader,
            source=source,
        )
    finally:
        gh._HarvestPlanItem = real_cls
        gh.ask_gemma_schema_map = real_ask

    print(f"custom source discover() calls : {source.discover_calls}")
    print(f"empty HF api list_datasets calls: {api.list_calls}")
    print(f"custom source open_stream calls : {source.open_calls}")
    print(f"custom source license calls     : {source.license_calls}")
    print(f"summary datasets_harvested      : {summary['datasets_harvested']}")
    print(f"summary datasets_checked        : {summary['datasets_checked']}")
    print(f"captured plan-item providers    : {seen}")

    checks = {
        "discovery routed through the custom source (discover called)": source.discover_calls >= 1,
        "empty HF api never consulted (list_datasets == 0)": api.list_calls == 0,
        "a real harvest happened (datasets_harvested == 1)": summary["datasets_harvested"] == 1,
        "plan items were captured (seen non-empty)": len(seen) > 0,
        "every captured provider == 'kaggle'": all(p == "kaggle" for p in seen),
        "no 'huggingface' provider captured": "huggingface" not in seen,
    }
    ok = True
    for name, passed in checks.items():
        print(f"  [{'PASS' if passed else 'FAIL'}] {name}")
        ok = ok and passed
    print(f"scratch dir: {tmp}")
    return 0 if ok else 1


if __name__ == "__main__":
    raise SystemExit(main())
