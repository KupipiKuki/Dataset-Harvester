"""
R-11 iter-2 QAQC: mutation testing of the r11 test file's assertions.

The iteration-1 test text is unrecoverable (the file is untracked and its
.pyc was regenerated), so the "were the 4 `match=` edits weakening?" question
is answered DIRECTLY: each mutation below breaks a specific property of the
message / of the strategy table. If a mutation that breaks a property leaves
the relevant test GREEN, that test does not pin that property.

Every mutation is applied to a SCRATCH COPY of the module; the repository's
module and tests are never modified.
"""
import os
import shutil
import subprocess
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
SCRATCH = Path(r"C:\Users\jmc53\AppData\Local\Temp\opencode\R11_iter2_mut")

FORMAT_TESTS = [
    "test_unknown_category_key_rejected",
    "test_unknown_harvester_key_rejected",
    "test_unknown_top_level_key_rejected",
    "test_unknown_local_llm_key_rejected",
]
F1_TESTS = [
    "test_non_string_top_level_key_is_a_config_error_not_a_crash",
    "test_non_string_harvester_key_is_a_config_error_not_a_crash",
    "test_non_string_local_llm_key_is_a_config_error_not_a_crash",
    "test_non_string_category_key_is_a_config_error_not_a_crash",
    "test_run_with_a_non_string_key_raises_config_error_not_a_crash",
]
F2_TESTS = [
    "test_apply_drops_stale_entries_for_categories_removed_from_the_config",
    "test_verifierless_apply_restores_the_exact_import_time_snapshot",
    "test_run_with_category_removed_from_config_drops_its_stale_strategy",
]

MUTATIONS = [
    # (id, description, old-substring, new-substring, tests that MUST fail)
    ("MU1", "join the RAW keys (the iteration-1 defect) -> the repr format is NOT pinned",
     'listed = ", ".join(sorted((repr(k) for k in extra), key=repr))',
     'listed = ", ".join(sorted(extra, key=repr))',
     FORMAT_TESTS),
    ("MU2", "omit the offending key from the message -> the key is NOT pinned",
     'listed = ", ".join(sorted((repr(k) for k in extra), key=repr))',
     'listed = "<keys omitted>"',
     FORMAT_TESTS + F1_TESTS),
    ("MU3", "omit the ALLOWED SET from the message -> the allowed set is NOT pinned",
     'return f"unknown {where} key(s): {listed} (allowed: {\', \'.join(sorted(allowed))})"',
     'return f"unknown {where} key(s): {listed}"',
     FORMAT_TESTS + F1_TESTS),
    ("MU4", "stringify with str() instead of repr() -> the repr form is NOT pinned",
     'listed = ", ".join(sorted((repr(k) for k in extra), key=repr))',
     'listed = ", ".join(sorted((str(k) for k in extra), key=repr))',
     FORMAT_TESTS + F1_TESTS),
    ("MU5", "raise a plain Exception instead of ConfigError -> the error TYPE is NOT pinned",
     "raise ConfigError(message)",
     "raise Exception(message)",
     FORMAT_TESTS + F1_TESTS),
    ("MU6", "drop the table reset (iteration-1 pop/restore) -> the F2 invariant is NOT pinned",
     "    FRESHNESS_STRATEGIES.clear()\n    FRESHNESS_STRATEGIES.update(_FRESHNESS_STRATEGY_DEFAULTS)",
     "    pass",
     F2_TESTS),
    ("MU7", "reset without clearing (stale removed-category entries survive) -> NOT pinned",
     "    FRESHNESS_STRATEGIES.clear()\n    FRESHNESS_STRATEGIES.update(_FRESHNESS_STRATEGY_DEFAULTS)",
     "    FRESHNESS_STRATEGIES.update(_FRESHNESS_STRATEGY_DEFAULTS)",
     F2_TESTS),
]


def run_mut(mid, desc, old, new, tests):
    d = SCRATCH / mid
    if d.exists():
        shutil.rmtree(d, ignore_errors=True)
    (d / "tests").mkdir(parents=True, exist_ok=True)
    src = (REPO / "gemma_dataset_harvester.py").read_text(encoding="utf-8")
    if old not in src:
        return {"error": "mutation anchor not found", "mutated": False}
    (d / "gemma_dataset_harvester.py").write_text(src.replace(old, new, 1), encoding="utf-8")
    shutil.copy2(REPO / "tests" / "test_remediation_r11.py", d / "tests" / "test_remediation_r11.py")
    shutil.copy2(REPO / "categories.yaml", d / "categories.yaml")
    sel = " or ".join(tests)
    env = dict(os.environ)
    env["PYTHONIOENCODING"] = "utf-8"
    env["PYTHONDONTWRITEBYTECODE"] = "1"
    p = subprocess.run(
        [sys.executable, "-m", "pytest", "tests/test_remediation_r11.py", "-q", "-p", "no:cacheprovider",
         "-k", sel, "--tb=no"],
        cwd=d, capture_output=True, text=True, env=env)
    out = p.stdout
    failed = [ln.split("::")[-1].split(" ")[0]
              for ln in out.splitlines() if ln.startswith("FAILED ")]
    # a target test counts as REACTED if any of its parametrisations failed
    reacted = [t for t in tests if any(f == t or f.startswith(t + "[") for f in failed)]
    green = [t for t in tests if t not in reacted]
    return {"mutated": True, "failed": failed, "n_failed": len(failed),
            "reacted": reacted, "green": green,
            "summary": out.strip().splitlines()[-1] if out.strip() else ""}


def main():
    print("=" * 78)
    print("MUTATION MATRIX — which property does each test group actually pin?")
    print("=" * 78)
    for mid, desc, old, new, tests in MUTATIONS:
        r = run_mut(mid, desc, old, new, tests)
        print("\n%s: %s" % (mid, desc))
        if not r.get("mutated"):
            print("   ERROR:", r["error"])
            continue
        print("   target tests: %d ; FAILED cases: %d ; tests that REACTED: %d ; GREEN: %d"
              % (len(tests), r["n_failed"], len(r["reacted"]), len(r["green"])))
        print("   failing cases:", ", ".join(sorted(set(r["failed"]))) or "(none)")
        if r["green"]:
            print("   GREEN despite the mutation (property NOT pinned by these):",
                  ", ".join(r["green"]))
        else:
            print("   => every target test reacted (property IS pinned by all of them)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
