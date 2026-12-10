"""KAGGLE-3 QAQC evidence script: build a D4-leak MUTANT in a scratch copy.

Mutation: at the global-claim branch, the READER's holdout draw wins over the
owner's claimed split (`split = claim["split"]` -> reader-draw). If the D4
split-ownership tests are non-vacuous, they must FAIL against this mutant.

Never touches the repo. Usage:
  python qa_qc/reports/kaggle3_qa_d4_leak_mutant.py --scratch <dir>
"""

import argparse
import shutil
from pathlib import Path

REPO = Path(r"C:\Git\Dataset Harvester")

ANCHOR = '                    split = claim["split"]\n'
MUTANT = (
    '                    split = "eval" if is_eval_holdout(rec, holdout_ratio) else "train"\n'
)


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--scratch", required=True)
    args = parser.parse_args()
    scratch = Path(args.scratch)
    (scratch / "tests").mkdir(parents=True, exist_ok=True)

    src = (REPO / "gemma_dataset_harvester.py").read_text(encoding="utf-8")
    count = src.count(ANCHOR)
    print(f"anchor occurrences in repo module: {count}")
    if count != 1:
        print("ABORT: anchor not unique")
        return 2
    patched = src.replace(ANCHOR, MUTANT, 1)
    compile(patched, "gemma_dataset_harvester.py", "exec")
    (scratch / "gemma_dataset_harvester.py").write_text(
        patched, encoding="utf-8", newline="\n"
    )
    shutil.copy(REPO / "tests" / "conftest.py", scratch / "tests" / "conftest.py")
    shutil.copy(
        REPO / "tests" / "test_cross_provider_dedup.py",
        scratch / "tests" / "test_cross_provider_dedup.py",
    )
    out = (scratch / "gemma_dataset_harvester.py").read_text(encoding="utf-8")
    print(f"mutant occurrences in scratch module: {out.count(MUTANT)}")
    print(f"scratch ready: {scratch}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
