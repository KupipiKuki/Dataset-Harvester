"""Shared test-suite fixtures (R-15 — L-6: environment independence).

The pre-R-15 suites were written against the built-in freshness world:
`dataset_freshness_auditor` was absent in every environment the suite had
run in, so `gemma_dataset_harvester.HAS_FRESHNESS_AUDITOR` was False at
import and every unpinned `check_freshness` call exercised the built-in
AST detector. That is the L-6 defect in the audit: install the external
package on the dev machine and the suite's verdicts silently change
meaning (the exact-reason pins in test_remediation_r7.py and the
quarantine-count pins in test_harvester.py route through the external
auditor instead).

The fix is the one the task row names — the flag becomes INJECTABLE and
deliberate, never environment-dependent:

- Every ordinary test runs in the BUILT-IN world: this conftest pins
  `HAS_FRESHNESS_AUDITOR = False` per-test via a DEDICATED
  pytest.MonkeyPatch instance owned by the fixture — deliberately NOT
  the shared function-scoped `monkeypatch` fixture, so a test that
  calls its own monkeypatch.undo() (an existing idiom in this suite)
  can never release the pin — whatever the import-time value was on
  this machine. The frozen suites keep their original meaning
  everywhere.
- Tests that deliberately exercise the EXTERNAL-hook world mark
  themselves `@pytest.mark.freshness_auditor_world`: the pin is skipped
  for them and they inject their own doubles (monkeypatch callables
  with hub-plausible contracts — the r6/r7/r11 stub pattern).
- The import-time True path itself is proven OUT-OF-PROCESS by
  test_remediation_r15.py's subprocess e2e with a stub package created
  in a temp dir (never in the repo), plus one importorskip-gated test
  that runs only when the package is genuinely importable.

Zero assertions are weakened by this fixture: it changes WHERE a
module-level flag's value comes from (an explicit per-test decision,
not the dev machine's site-packages), which is exactly what the
acceptance criterion "suite green with and without
dataset_freshness_auditor importable" demands of the frozen files.
"""

import sys
from pathlib import Path

import pytest

# Same sys.path bootstrap every test file uses (conftest is imported
# before the test modules, so it must stand on its own).
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import gemma_dataset_harvester as gh  # noqa: E402


def pytest_configure(config: pytest.Config) -> None:
    """Registers the marker so opt-out tests never raise
    PytestUnknownMarkWarning."""
    config.addinivalue_line(
        "markers",
        "freshness_auditor_world: this test deliberately exercises the "
        "external dataset_freshness_auditor world (conftest skips its "
        "built-in-world flag pin; the test injects its own doubles).",
    )
    # R-16 (auditor R-14 CI item): the parallel-speed leg's de-flake
    # marker. Nothing in the suite selects with it by default — CI runs
    # the timing-sensitive leg via `-m parallel_speed` in a best-of-3
    # job; registered here so that selection never warns.
    config.addinivalue_line(
        "markers",
        "parallel_speed: the R-14 wall-clock speedup test (timing-"
        "sensitive; CI runs it in a best-of-3 de-flake leg).",
    )


@pytest.fixture(autouse=True)
def _pin_builtin_freshness_world(request: pytest.FixtureRequest):
    """L-6 pin: ordinary tests always observe the BUILT-IN freshness
    path (HAS_FRESHNESS_AUDITOR False), independent of whether the
    external package is importable on this machine. Marked tests opt
    out and own the flag's value themselves.

    UNDO-ROBUSTNESS GUARANTEE (auditor RC1, iteration 2): the pin is
    held by a DEDICATED pytest.MonkeyPatch instance owned by this
    fixture, NOT by the shared function-scoped `monkeypatch` fixture —
    a test calling its own monkeypatch.undo() (an existing idiom in
    this suite) releases only its own patches and cannot re-open the
    external-hook world. The only SUPPORTED opt-out is the
    freshness_auditor_world marker (a test-local setattr on the module
    attribute is always possible, of course — it is simply that test's
    own responsibility, and the pin re-arms on the next test). Pinned by
    test_builtin_world_pin_survives_test_local_monkeypatch_undo."""
    if request.node.get_closest_marker("freshness_auditor_world") is not None:
        return
    mp = pytest.MonkeyPatch()
    mp.setattr(gh, "HAS_FRESHNESS_AUDITOR", False)
    request.addfinalizer(mp.undo)


@pytest.fixture(autouse=True)
def _restore_run_owned_seams():
    """R-16 (carried R-14 audit (a), BINDING): suite-wide snapshot/restore
    of BOTH run()-owned process-global seams — RUN_PARALLEL_SETTINGS
    (rewritten by run() once per entry from the CLI flags) and
    FRESHNESS_STRATEGIES (rewired by run()'s _apply_verifier_strategies)
    — plus the R-16 cache-bypass switch SCHEMA_CACHE_READS_ENABLED (the
    same run()-only-writer shape). Closes the r12/r13
    FRESHNESS_STRATEGIES dirty-table leak and the seam-leak class
    generally, for EVERY file and every ordering: a test that calls
    run(--workers 4) leaves the process globals exactly as it found
    them, so a LATER direct harvest_category / fetch_top_datasets call
    that omits the workers argument resolves to the import-time serial
    baseline instead of silently inheriting the previous test's flags.

    Restores by clear()+update() (dicts) and direct assignment (bool),
    landing LAST in teardown: module-local seam fixtures (r14/r15's
    own) restore first, this conftest fixture takes the final word, so
    the suite-visible state after every test is the setup snapshot.
    Pinned permanently by the cross-file witness pair in
    tests/test_remediation_r16.py: a real run(--workers 4,
    verifier-carrying config) followed by a direct-caller test that
    asserts the import-time baseline and observes no pool."""
    parallel_snapshot = dict(gh.RUN_PARALLEL_SETTINGS)
    freshness_snapshot = dict(gh.FRESHNESS_STRATEGIES)
    cache_reads_snapshot = gh.SCHEMA_CACHE_READS_ENABLED
    yield
    gh.RUN_PARALLEL_SETTINGS.clear()
    gh.RUN_PARALLEL_SETTINGS.update(parallel_snapshot)
    gh.FRESHNESS_STRATEGIES.clear()
    gh.FRESHNESS_STRATEGIES.update(freshness_snapshot)
    if gh.SCHEMA_CACHE_READS_ENABLED != cache_reads_snapshot:
        gh.SCHEMA_CACHE_READS_ENABLED = cache_reads_snapshot
