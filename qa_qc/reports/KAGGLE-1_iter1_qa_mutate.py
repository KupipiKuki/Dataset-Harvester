"""KAGGLE-1 iter1 QAQC non-vacuity / falsification driver (read-only wrt repo).

- Copies the module + tests/conftest.py + tests/test_kaggle_source.py into a
  fresh scratch dir under Temp\\opencode, applies one textual mutation at a
  time, and runs the new test file there. Records pass/fail per mutation.
- Control: un-mutated scratch copy must be 18 passed.
- Pre-fix: git worktree at 31c21df + the new test file must FAIL to collect.
"""

import shutil
import subprocess
import sys
from pathlib import Path

REPO = Path(r"O:\Data\Programming\Github\Dataset Harvester")
SCRATCH = Path(r"C:\Users\jmc53\AppData\Local\Temp\opencode\dh_kaggle1_qa_mut")

MUTATIONS = {
    "M1-discovery-direct": (
        '    candidates = source.discover(\n        cat_cfg["search_query"],',
        '    candidates = fetch_top_datasets(\n        api,\n        cat_cfg["search_query"],',
    ),
    "M2-bulk-open-direct": (
        "            stream, bulk_split, bulk_config = source.open_stream(\n"
        "                ds_id, split=item.split, config=item.config, revision=sha,",
        "            stream, bulk_split, bulk_config = _open_dataset_stream(\n"
        "                loader, ds_id, split=item.split, config=item.config, revision=sha,",
    ),
    "M3-license-direct": (
        "        license_value = source.extract_license(ds_info)",
        "        license_value = _extract_dataset_license(ds_info)",
    ),
    "M4-preview-fresh-hf-source": (
        "[(lambda item=item: _preview_fetch(source, item)) for item in plans],",
        "[(lambda item=item: _preview_fetch(HuggingFaceSource(api=api, loader=loader), item)) for item in plans],",
    ),
    "M5-key-namespaces-hf": (
        '    if provider == HF_PROVIDER:\n        return dataset_id\n    return f"{provider}:{dataset_id}"',
        '    return f"{provider}:{dataset_id}"',
    ),
    "M6-provider-hardcoded": (
        "provider=source.provider)",
        "provider=HF_PROVIDER)",
    ),
}


def run_pytest(cwd: Path, extra=()):
    proc = subprocess.run(
        [sys.executable, "-m", "pytest", "tests/test_kaggle_source.py", "-q",
         "--tb=no", "-rf", *extra],
        cwd=str(cwd), capture_output=True, text=True, timeout=600,
    )
    tail = [l for l in proc.stdout.splitlines() if l.strip()]
    summary = tail[-1] if tail else "(no output)"
    failed = [l for l in tail if l.startswith("FAILED")]
    return proc.returncode, summary, failed, proc.stderr[-400:]


def fresh_scratch() -> Path:
    if SCRATCH.exists():
        shutil.rmtree(SCRATCH, ignore_errors=True)
    (SCRATCH / "tests").mkdir(parents=True)
    shutil.copy(REPO / "gemma_dataset_harvester.py", SCRATCH / "gemma_dataset_harvester.py")
    shutil.copy(REPO / "tests" / "conftest.py", SCRATCH / "tests" / "conftest.py")
    shutil.copy(REPO / "tests" / "test_kaggle_source.py", SCRATCH / "tests" / "test_kaggle_source.py")
    return SCRATCH


def main() -> int:
    print(f"scratch: {SCRATCH}")
    # Control: un-mutated copy
    s = fresh_scratch()
    rc, summary, failed, err = run_pytest(s)
    print(f"CONTROL un-mutated scratch: rc={rc} {summary} failed={failed}")

    for name, (old, new) in MUTATIONS.items():
        s = fresh_scratch()
        mod = s / "gemma_dataset_harvester.py"
        text = mod.read_text(encoding="utf-8")
        n = text.count(old)
        if n != 1:
            print(f"{name}: MUTATION ANCHOR NOT UNIQUE (count={n}) — skipped")
            continue
        mod.write_text(text.replace(old, new), encoding="utf-8", newline="")
        rc, summary, failed, err = run_pytest(s)
        verdict = "CAUGHT" if rc != 0 else "NOT CAUGHT (tests still green)"
        print(f"{name}: rc={rc} {summary} -> {verdict}")
        for f in failed:
            print(f"    {f}")
        if rc == 0:
            print(f"    stderr tail: {err}")

    # Pre-fix worktree falsification
    wt = Path(r"C:\Users\jmc53\AppData\Local\Temp\opencode\dh_kaggle1_qa_prefix_wt")
    if wt.exists():
        subprocess.run(["git", "-C", str(REPO), "worktree", "remove", "--force", str(wt)],
                       capture_output=True)
    subprocess.run(["git", "-C", str(REPO), "worktree", "add", str(wt), "31c21df"],
                   capture_output=True, text=True, check=True)
    shutil.copy(REPO / "tests" / "test_kaggle_source.py", wt / "tests" / "test_kaggle_source.py")
    rc, summary, failed, err = run_pytest(wt)
    print(f"PREFIX worktree@31c21df + new tests: rc={rc} {summary}")
    for line in (err or "").splitlines()[:6]:
        print(f"    {line}")
    # confirm the pre-fix module lacks the symbols
    pre = (wt / "gemma_dataset_harvester.py").read_text(encoding="utf-8")
    print("pre-fix module has HuggingFaceSource:", "class HuggingFaceSource" in pre,
          "| qualified_dataset_key:", "def qualified_dataset_key" in pre)
    subprocess.run(["git", "-C", str(REPO), "worktree", "remove", "--force", str(wt)],
                   capture_output=True)
    print("DONE")
    return 0


if __name__ == "__main__":
    sys.exit(main())
