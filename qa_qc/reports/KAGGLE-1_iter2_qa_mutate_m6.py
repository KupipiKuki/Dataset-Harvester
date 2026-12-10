"""QAQC iter2 firsthand M6 mutation driver (evidence script, read-only on repo).

Usage: python qa_qc/reports/KAGGLE-1_iter2_qa_mutate_m6.py <scratch_dir>

Applies the auditor's M6 mutation to the SCRATCH COPY of
gemma_dataset_harvester.py at gh:6432:
    provider=source.provider  ->  provider='huggingface'
Asserts the target line occurs exactly once before replacing, prints the
mutated line, and refuses to touch the repo file (path must not be inside
the repo). The repo file is verified unmutated separately by grep.
"""
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]

OLD = "item = _HarvestPlanItem(ds_id, rank_source, sha, last_mod, provider=source.provider)"
NEW = "item = _HarvestPlanItem(ds_id, rank_source, sha, last_mod, provider='huggingface')"


def main() -> int:
    scratch = Path(sys.argv[1]).resolve()
    target = scratch / "gemma_dataset_harvester.py"
    if REPO.resolve() in target.parents or target.parent.resolve() == REPO.resolve():
        print("REFUSING: target is inside the repo")
        return 2
    s = target.read_text(encoding="utf-8")
    n = s.count(OLD)
    print(f"scratch copy : {target}")
    print(f"occurrences of unmutated gh:6432 line: {n}")
    if n != 1:
        print("ABORT: expected exactly 1 occurrence")
        return 3
    target.write_text(s.replace(OLD, NEW), encoding="utf-8", newline="")
    line = target.read_text(encoding="utf-8").splitlines()[6431]
    print(f"mutated line 6432 now reads: {line}")
    assert "provider='huggingface'" in line
    # repo file must still be unmutated
    repo_s = (REPO / "gemma_dataset_harvester.py").read_text(encoding="utf-8")
    print(f"repo gh:6432 still unmutated: {OLD in repo_s and NEW not in repo_s}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
