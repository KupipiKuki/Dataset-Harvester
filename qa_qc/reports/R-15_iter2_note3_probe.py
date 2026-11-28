"""SCRATCH ONLY -- note-3 arithmetic probe (R-15 iteration 2).

Replays the crash-window scenario of
tests/test_remediation_r15.py::test_revise_crash_between_staging_write_and_claim_is_idempotent_on_retry
and quantifies the observed records_saved over-count: DB row vs the actual
number of records present in the corpus staging / compacted corpus files.
"""
import json
import sys
from dataclasses import dataclass
from pathlib import Path
from typing import Any

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import gemma_dataset_harvester as gh
from gemma_dataset_harvester import HarvesterStateDB, harvest_category

QA_MAP = {
    "accept": True, "reason": "code column", "header_col": None,
    "target_col": "content", "test_col": None, "is_raw_code_file": False,
}
STALE = "def legacy(df):\n    return list(df.iteritems())\n"


@dataclass
class _Card:
    license: Any = None


@dataclass
class _DS:
    id: str
    sha: str
    last_modified: str
    gated: bool = False
    card_data: Any = None


class _API:
    def __init__(self, items):
        self.items = items

    def list_datasets(self, search=None, sort=None, limit=None, expand=None):
        return list(self.items) if sort == "downloads" else []


def llm(**kwargs):
    return dict(QA_MAP)


def main(tmp: Path):
    import tempfile
    with tempfile.TemporaryDirectory() as td:
        tmp = Path(td)
        cfg = {
            "top_k": 5, "max_samples_per_dataset": 50, "eval_holdout_ratio": 0.25,
            "output_dir": str(tmp / "out"),
            "local_llm": {"model": "m", "base_url": "http://127.0.0.1:1/v1", "api_key": "k"},
        }
        db = HarvesterStateDB(str(tmp / "state.db"))
        gh.ask_gemma_schema_map = llm
        harvest_category(
            "python", {"search_query": "q", "modality": "code"}, cfg,
            _API([_DS("org/crashq", "sha1", "2026-01-01", card_data=_Card("mit"))]), db,
            dataset_loader=lambda ds_id, split="train", streaming=True: iter([{"content": STALE}]),
        )
        out_dir = tmp / "out" / "python"
        qslot = gh._quarantine_staging_path(out_dir, "org/crashq", "sha1")
        dest = gh._corpus_staging_path(out_dir, "org/crashq", "sha1")
        stale_code = gh._read_jsonl(qslot)[0]["full_code"]
        revised_code, rules = gh._rewrite_deprecated_code(stale_code)
        content_sha = gh._content_sha256(revised_code)

        def boom(*a, **k):
            raise RuntimeError("simulated crash between staging write and claim")

        orig = db.claim_category_occurrence
        db.claim_category_occurrence = boom
        try:
            gh.revise_category("python", cfg, db)
        except RuntimeError as exc:
            print("CRASH observed:", exc)
        db.claim_category_occurrence = orig

        print("after crash: dest records        =", len(gh._read_jsonl(dest)))
        print("after crash: occurrence claimed  =", db.lookup_category_occurrence(content_sha, "python"))
        print("after crash: slot exists         =", qslot.exists())
        row_before = db.dataset_row("org/crashq", "python")
        print("after crash: DB records_saved    =", row_before["records_saved"])

        summary = gh.revise_category("python", cfg, db)
        print("retry summary                    =", {k: summary[k] for k in
              ("revised_records", "quarantine_remaining", "duplicates_skipped",
               "cross_category_duplicates")})
        dest_records = gh._read_jsonl(dest)
        row_after = db.dataset_row("org/crashq", "python")
        print("after retry: dest records        =", len(dest_records))
        print("after retry: slot exists         =", qslot.exists())
        print("after retry: DB records_saved    =", row_after["records_saved"])
        print("after retry: DB schema_json payload =", json.loads(row_after["schema_json"]))
        corpus_files = sorted(gh._corpus_staging_files(out_dir))
        print("corpus staging files:", [p.name for p in corpus_files])
        for p in corpus_files:
            print("   ", p.name, "records =", len(gh._read_jsonl(p)))
        # compacted corpus output
        for p in sorted(out_dir.rglob("*")):
            if p.is_file() and p.suffix in (".jsonl", ".json") and "staging" not in str(p):
                try:
                    n = len(gh._read_jsonl(p))
                except Exception:
                    n = "?"
                print("non-staging output:", p.name, "records =", n)
        db.close()


if __name__ == "__main__":
    main(Path(sys.argv[1]))