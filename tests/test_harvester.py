"""
Mock Unit Test Suite for Gemma Dataset Harvester.
Validates:
1. Top-K discovery deduplication across downloads -> likes -> trending_score (and gated filtering).
2. Local Gemma OpenAI-compatible HTTP schema mapping (accept raw code, accept QA, reject irrelevant).
3. Python AST slicing, deprecated-code quarantine routing, and leak-free train/eval splitting.
4. SQLite state tracking: skips unchanged datasets on re-run, re-harvests when upstream SHA updates.
"""

import json
import sys
import tempfile
import threading
from dataclasses import dataclass
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path
from typing import Dict, List

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from gemma_dataset_harvester import (
    HarvesterStateDB,
    fetch_top_datasets,
    harvest_category,
    slice_python_functions,
)


@dataclass
class MockDatasetInfo:
    id: str
    sha: str
    last_modified: str
    gated: bool = False


class MockHfApi:
    def __init__(self, catalogs: Dict[str, List[MockDatasetInfo]]):
        self.catalogs = catalogs

    def list_datasets(self, search: str, sort: str, limit: int = 40):
        return self.catalogs.get(sort, [])[:limit]


class MockGemmaHandler(BaseHTTPRequestHandler):
    def do_POST(self):
        length = int(self.headers.get("Content-Length", 0))
        body = json.loads(self.rfile.read(length).decode("utf-8"))
        user_prompt = body["messages"][-1]["content"]

        if "org/py-raw-scripts" in user_prompt:
            reply = {
                "accept": True,
                "reason": "Raw Python source files suitable for AST slicing.",
                "header_col": None,
                "target_col": "content",
                "test_col": None,
                "is_raw_code_file": True,
            }
        elif "org/py-paired-qa" in user_prompt:
            reply = {
                "accept": True,
                "reason": "Clean Python instruction/code/test pairs.",
                "header_col": "prompt",
                "target_col": "solution",
                "test_col": "tests",
                "is_raw_code_file": False,
            }
        else:
            reply = {
                "accept": False,
                "reason": "Irrelevant image-only dataset.",
                "header_col": None,
                "target_col": None,
                "test_col": None,
                "is_raw_code_file": False,
            }

        resp = json.dumps({"choices": [{"message": {"content": json.dumps(reply)}}]}).encode("utf-8")
        self.send_response(200)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(resp)))
        self.end_headers()
        self.wfile.write(resp)

    def log_message(self, format, *args):
        pass


def test_discovery_deduplication_and_gated_filter():
    api = MockHfApi(
        {
            "downloads": [
                MockDatasetInfo("org/ds-a", "sha1", "2026-10-01"),
                MockDatasetInfo("org/gated-ds", "shaX", "2026-10-01", gated=True),
                MockDatasetInfo("org/ds-b", "sha2", "2026-10-01"),
            ],
            "likes": [
                MockDatasetInfo("org/ds-a", "sha1", "2026-10-01"),
                MockDatasetInfo("org/ds-c", "sha3", "2026-10-02"),
            ],
            "trending_score": [
                MockDatasetInfo("org/ds-b", "sha2", "2026-10-01"),
                MockDatasetInfo("org/ds-d", "sha4", "2026-10-05"),
            ],
        }
    )
    ordered = fetch_top_datasets(api, search_query="python", top_k=5)
    ids = [ds.id for _, ds in ordered]
    assert ids == ["org/ds-a", "org/ds-b", "org/ds-c", "org/ds-d"]
    assert "org/gated-ds" not in ids


def test_python_ast_slicer():
    src = (
        "def calc_power(v: float, i: float) -> float:\n"
        "    \"\"\"Computes apparent power.\"\"\"\n"
        "    if v < 0:\n"
        "        raise ValueError('Voltage must be non-negative')\n"
        "    return v * i\n"
    )
    sliced = slice_python_functions(src)
    assert len(sliced) == 1
    header, full_code = sliced[0]
    assert "def calc_power" in header
    assert "Computes apparent power." in header
    assert "return v * i" in full_code


def test_end_to_end_harvest_quarantine_and_update_tracking():
    server = HTTPServer(("127.0.0.1", 0), MockGemmaHandler)
    port = server.server_address[1]
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()

    try:
        with tempfile.TemporaryDirectory() as tmp:
            tmp_path = Path(tmp)
            db = HarvesterStateDB(str(tmp_path / "state.db"))

            raw_py_sample = (
                "def compute_rms(vals: list) -> float:\n"
                "    \"\"\"Compute RMS of a list of numbers.\"\"\"\n"
                "    if not vals:\n"
                "        return 0.0\n"
                "    total = sum(x * x for x in vals)\n"
                "    return (total / len(vals)) ** 0.5\n"
            )
            mock_streams = {
                "org/py-raw-scripts": [{"content": raw_py_sample}],
                "org/py-paired-qa": [
                    {
                        "prompt": "def add(a: int, b: int) -> int:",
                        "solution": "def add(a: int, b: int) -> int:\n    return a + b",
                        "tests": ["assert add(2, 3) == 5"],
                    },
                    {
                        "prompt": "def legacy_fn(df):",
                        "solution": "def legacy_fn(df):\n    return list(df.iteritems())",
                        "tests": [],
                    },
                ],
                "org/cat-images": [{"image_url": "http://example.com/cat.png"}],
            }

            def mock_loader(ds_id: str, split: str = "train", streaming: bool = True):
                return iter(mock_streams[ds_id])

            api = MockHfApi(
                {
                    "downloads": [
                        MockDatasetInfo("org/py-raw-scripts", "sha_v1", "2026-11-01"),
                        MockDatasetInfo("org/cat-images", "sha_img", "2026-11-01"),
                    ],
                    "likes": [MockDatasetInfo("org/py-paired-qa", "sha_qa1", "2026-11-02")],
                    "trending_score": [MockDatasetInfo("org/py-raw-scripts", "sha_v1", "2026-11-01")],
                }
            )

            global_cfg = {
                "top_k": 5,
                "max_samples_per_dataset": 50,
                "eval_holdout_ratio": 0.25,
                "output_dir": str(tmp_path / "out"),
                "local_llm": {
                    "model": "gemma3:12b",
                    "base_url": f"http://127.0.0.1:{port}/v1",
                    "api_key": "local",
                },
            }
            cat_cfg = {"search_query": "python code", "modality": "code", "seq_len": 256}

            # Pass 1: Initial Harvest
            res1 = harvest_category("python", cat_cfg, global_cfg, api, db, dataset_loader=mock_loader)
            assert res1["datasets_harvested"] == 2
            assert res1["datasets_rejected"] == 1
            assert res1["quarantined"] == 1
            assert (res1["train_rows"] + res1["eval_rows"]) == 2

            # Verify 0% overlap between train and eval
            train_lines = (tmp_path / "out" / "python" / "train.jsonl").read_text(encoding="utf-8").splitlines()
            eval_lines = (tmp_path / "out" / "python" / "eval.jsonl").read_text(encoding="utf-8").splitlines()
            assert set(train_lines).isdisjoint(set(eval_lines))

            # Pass 2: Re-run with identical SHAs -> all 3 datasets skipped
            res2 = harvest_category("python", cat_cfg, global_cfg, api, db, dataset_loader=mock_loader)
            assert res2["datasets_skipped"] == 3
            assert res2["datasets_harvested"] == 0

            # Pass 3: Upstream SHA changes on org/py-paired-qa -> only that dataset re-harvested
            api.catalogs["likes"] = [MockDatasetInfo("org/py-paired-qa", "sha_qa2_UPDATED", "2026-11-20")]
            res3 = harvest_category("python", cat_cfg, global_cfg, api, db, dataset_loader=mock_loader)
            assert res3["datasets_skipped"] == 2
            assert res3["datasets_harvested"] == 1

            db.close()
    finally:
        server.shutdown()


if __name__ == "__main__":
    test_discovery_deduplication_and_gated_filter()
    test_python_ast_slicer()
    test_end_to_end_harvest_quarantine_and_update_tracking()
    print("ALL HARVESTER MOCK UNIT TESTS PASSED.")
