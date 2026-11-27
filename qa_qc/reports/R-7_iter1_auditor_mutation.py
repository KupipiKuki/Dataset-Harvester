"""QAQC R-7 iter1 side probe: what happens end-to-end if the external auditor
mutates the frozenset it is handed (the coder's flagged risk)?

Runs a real harvest_category with HAS_FRESHNESS_AUDITOR forced True and a stub
that calls deprecated_symbols.add(...), then reports the observed failure mode.
"""
import sys
import tempfile
from dataclasses import dataclass
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
import gemma_dataset_harvester as gh

QA = {"accept": True, "reason": "r", "header_col": "prompt", "target_col": "solution",
      "test_col": None, "is_raw_code_file": False}
CODE = 'def add(a, b):\n    return a + b'


@dataclass
class DS:
    id: str
    sha: str = "s1"
    last_modified: str = "2026-01-01"
    gated: bool = False


class API:
    def __init__(self, items):
        self.items = items

    def list_datasets(self, search=None, sort=None, limit=None):
        return self.items if sort == "downloads" else []


def mutating(record, deprecated_symbols=None, run_strict_deprecation_check=None):
    deprecated_symbols.add("append")  # what a mutable-set API would do
    return ("FRESH", [])


def main():
    tmp = Path(tempfile.mkdtemp(prefix="r7mut_", dir=str(tempfile.gettempdir())))
    cfg = {"top_k": 5, "max_samples_per_dataset": 50, "eval_holdout_ratio": 0.25,
           "output_dir": str(tmp / "out"), "local_llm": {"model": "m", "base_url": "http://x", "api_key": "k"}}
    db = gh.HarvesterStateDB(str(tmp / "s.db"))
    orig_has, orig_audit = gh.HAS_FRESHNESS_AUDITOR, getattr(gh, "audit_python_record", None)
    gh.HAS_FRESHNESS_AUDITOR = True
    gh.audit_python_record = mutating
    gh.ask_gemma_schema_map = lambda **kw: dict(QA)
    try:
        try:
            res = gh.harvest_category(
                "python", {"search_query": "q", "modality": "text"}, cfg,
                API([DS("org/x")]), db,
                dataset_loader=lambda i, split="train", streaming=True: iter([{"prompt": "p", "solution": CODE}]),
            )
            print(f"harvest completed: {res}")
        except Exception as exc:  # noqa: BLE001 - observation only
            print(f"harvest RAISED {type(exc).__name__}: {exc} (category run aborted)")
        row = db.conn.execute("SELECT status FROM harvested_datasets").fetchone()
        print(f"dataset row after the failure: {row}")
    finally:
        gh.HAS_FRESHNESS_AUDITOR = orig_has
        if orig_audit is not None:
            gh.audit_python_record = orig_audit
        else:
            delattr(gh, "audit_python_record")
        db.close()


if __name__ == "__main__":
    main()