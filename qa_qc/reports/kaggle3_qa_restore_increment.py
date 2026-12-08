"""KAGGLE-3 QAQC evidence script: rebuild the REJECTED iteration-1 increment
(the claim-branch `duplicate_sources` attribution) inside a SCRATCH COPY of
the module, so the invariant test can be shown to fail when it is restored.

Never touches the repo: reads the repo module, writes the patched module to
the scratch dir given by --scratch.

Usage:
  python qa_qc/reports/kaggle3_qa_restore_increment.py --scratch <dir>
"""

import argparse
import shutil
import sys
from pathlib import Path

REPO = Path(r"C:\Git\Dataset Harvester")

ANCHOR = (
    '                    if claim["first_category"] != category:\n'
    '                        summary["cross_category_duplicates"] += 1\n'
)
INCREMENT = (
    '                    summary["duplicate_sources"][\n'
    '                        provider_of_dataset_id(claim["first_source_dataset"])\n'
    '                    ] += 1\n'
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
        print("ABORT: anchor not unique — refusing to patch blindly")
        return 2
    patched = src.replace(ANCHOR, ANCHOR + INCREMENT, 1)

    # sanity: the patched module must still compile
    compile(patched, "gemma_dataset_harvester.py", "exec")

    (scratch / "gemma_dataset_harvester.py").write_text(
        patched, encoding="utf-8", newline="\n"
    )
    shutil.copy(REPO / "tests" / "conftest.py", scratch / "tests" / "conftest.py")
    shutil.copy(
        REPO / "tests" / "test_cross_provider_dedup.py",
        scratch / "tests" / "test_cross_provider_dedup.py",
    )
    # prove the increment landed exactly once
    out = (scratch / "gemma_dataset_harvester.py").read_text(encoding="utf-8")
    print(f"increment occurrences in scratch module: {out.count(INCREMENT)}")
    print(f"scratch ready: {scratch}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
