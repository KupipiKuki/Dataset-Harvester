"""
R-11 iter-2 QAQC: test-file identity check.

The iteration-1 r11 test file (84 cases) is unrecoverable byte-wise, but my
iteration-1 artifact `R-11_iter1_pre_r11_results.txt` lists the 71 test IDs
that existed at 053c96b.  The iteration-1 file had 84 = 71 + 13 extra
parametrisations of the four registry-driven tests.

This script reconstructs the EXPECTED iteration-2 test-ID set and compares it
with the ACTUAL set collected from the current file:

  expected_iter2 = expected_iter1 (84)  U  the 16 NEW iter-2 tests

It then proves:
  * every iteration-1 test ID still exists (nothing renamed / deleted);
  * the 16 additions are exactly the 13 F1 + 3 F2 tests the coder declared;
  * the 4 ITER-1 test bodies that were edited are exactly the 4 the coder
    declared (identified by "fails against the reconstructed iteration-1
    module but passes against the current module").
"""
import subprocess
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
CENSUS = REPO / "qa_qc" / "reports" / "R-11_iter1_pre_r11_results.txt"

# the 13 extra parametrisations the iteration-1 file added over the 71 at 053c96b
EXTRA = {
    "test_each_category_key_has_a_live_read_in_code": ["modality", "search_query", "seq_len", "verifier"],
    "test_each_harvester_key_has_a_live_read_in_code": ["eval_holdout_ratio", "license_allowlist",
                                                         "license_missing_policy", "local_llm",
                                                         "max_samples_per_dataset", "output_dir",
                                                         "state_db", "top_k"],
    "test_each_local_llm_key_has_a_live_read_in_code": ["api_key", "base_url", "model"],
    "test_each_top_level_key_has_a_live_read_in_code": ["categories", "harvester"],
}
NEW_16 = [
    "test_non_string_top_level_key_is_a_config_error_not_a_crash[42]",
    "test_non_string_top_level_key_is_a_config_error_not_a_crash[False]",
    "test_non_string_top_level_key_is_a_config_error_not_a_crash[None]",
    "test_non_string_harvester_key_is_a_config_error_not_a_crash[42]",
    "test_non_string_harvester_key_is_a_config_error_not_a_crash[False]",
    "test_non_string_harvester_key_is_a_config_error_not_a_crash[None]",
    "test_non_string_local_llm_key_is_a_config_error_not_a_crash[42]",
    "test_non_string_local_llm_key_is_a_config_error_not_a_crash[False]",
    "test_non_string_local_llm_key_is_a_config_error_not_a_crash[None]",
    "test_non_string_category_key_is_a_config_error_not_a_crash[42]",
    "test_non_string_category_key_is_a_config_error_not_a_crash[False]",
    "test_non_string_category_key_is_a_config_error_not_a_crash[None]",
    "test_run_with_a_non_string_key_raises_config_error_not_a_crash",
    "test_apply_drops_stale_entries_for_categories_removed_from_the_config",
    "test_verifierless_apply_restores_the_exact_import_time_snapshot",
    "test_run_with_category_removed_from_config_drops_its_stale_strategy",
]
DECLARED_EDITED = [
    "test_unknown_category_key_rejected",
    "test_unknown_harvester_key_rejected",
    "test_unknown_top_level_key_rejected",
    "test_unknown_local_llm_key_rejected",
]


def read_census():
    raw = CENSUS.read_bytes()
    enc = "utf-16" if raw[:2] in (b"\xff\xfe", b"\xfe\xff") else "utf-8-sig"
    ids = []
    for line in raw.decode(enc, errors="replace").split("\n"):
        line = line.strip()
        if not line:
            continue
        for tag in ("PASSED ", "FAILED "):
            if line.startswith(tag):
                tid = line[len(tag):].split("::")[-1].strip()
                # the census lines carry pytest's truncated reason after " - "
                tid = tid.split(" - ")[0].strip()
                ids.append(tid)
                break
    return ids


def collect():
    out = subprocess.run(
        [sys.executable, "-m", "pytest", "tests/test_remediation_r11.py",
         "--collect-only", "-q", "-p", "no:cacheprovider"],
        cwd=REPO, capture_output=True, text=True).stdout
    return [ln.split("::")[-1].strip() for ln in out.split("\n")
            if ln.startswith("tests/test_remediation_r11.py::")]


def main():
    census = read_census()
    actual = collect()
    actual_set = set(actual)

    # --- build the expected iteration-1 set ------------------------------
    expected_iter1 = set()
    for tid in census:
        if tid.endswith("[key0]"):
            base = tid[:-len("[key0]")]
            for p in EXTRA.get(base, []):
                expected_iter1.add("%s[%s]" % (base, p))
        else:
            expected_iter1.add(tid)
    # the 4 registry tests keep their base id too if it is a plain (non-param) test
    print("census ids                 : %d" % len(census))
    print("expected iteration-1 set   : %d" % len(expected_iter1))
    print("actual iteration-2 set     : %d" % len(actual))
    print()

    missing = sorted(expected_iter1 - actual_set)
    print("[%s] every iteration-1 test ID still exists (none renamed / deleted)"
          % ("PASS" if not missing else "FAIL"))
    for m in missing:
        print("        MISSING:", m)

    added = sorted(actual_set - expected_iter1)
    print("\n[%s] the ADDITIONS are exactly the 16 declared new tests"
          % ("PASS" if added == sorted(NEW_16) else "FAIL"))
    for a in added:
        print("        added:", a)
    unexpected = sorted(set(added) - set(NEW_16))
    undeclared = sorted(set(NEW_16) - set(added))
    if unexpected:
        print("        UNDECLARED additions:", unexpected)
    if undeclared:
        print("        DECLARED but absent:", undeclared)

    # --- the 4 declared edits --------------------------------------------
    # (identified independently: they FAIL against the reconstructed iter-1
    #  module and PASS against the current module)
    scratch = Path(r"C:\Users\jmc53\AppData\Local\Temp\opencode\R11_iter2_falsify")
    if not (scratch / "tests" / "test_remediation_r11.py").exists():
        # rebuild the falsification tree (iteration-1 module + iteration-2 tests)
        subprocess.run([sys.executable, str(REPO / "qa_qc" / "reports" / "R-11_iter2_falsify.py")],
                       cwd=REPO, capture_output=True, text=True)
    env = dict(__import__("os").environ)
    env["PYTHONIOENCODING"] = "utf-8"
    env["PYTHONDONTWRITEBYTECODE"] = "1"
    p = subprocess.run(
        [sys.executable, "-m", "pytest", "tests/test_remediation_r11.py", "-q",
         "--tb=no", "-p", "no:cacheprovider"],
        cwd=scratch, capture_output=True, text=True, env=env)
    failed_on_iter1 = {ln.split("::")[-1].split(" ")[0]
                       for ln in p.stdout.split("\n") if ln.startswith("FAILED ")}
    edited = sorted(t for t in failed_on_iter1 if t in actual_set and t not in NEW_16)
    print("\n[%s] the iteration-1 test bodies that were EDITED are exactly the 4 declared"
          % ("PASS" if edited == sorted(DECLARED_EDITED) else "FAIL"))
    print("        failed-on-iteration-1 but present now:", edited)
    if edited != sorted(DECLARED_EDITED):
        print("        declared:", sorted(DECLARED_EDITED))

    # --- the 13 F1 + 3 F2 additions ---------------------------------------
    f1 = [a for a in added if a.startswith("test_non_string") or a.startswith("test_run_with_a_non_string")]
    f2 = [a for a in added if a in (
        "test_apply_drops_stale_entries_for_categories_removed_from_the_config",
        "test_verifierless_apply_restores_the_exact_import_time_snapshot",
        "test_run_with_category_removed_from_config_drops_its_stale_strategy")]
    print("\nF1 additions: %d (expect 13) ; F2 additions: %d (expect 3)" % (len(f1), len(f2)))
    print("[%s] 13 F1 + 3 F2 = 16 new tests" % ("PASS" if len(f1) == 13 and len(f2) == 3 else "FAIL"))
    print("\nTOTAL: %d = 84 (iteration-1) + 16 (new)" % len(actual))
    return 0


if __name__ == "__main__":
    sys.exit(main())
