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
    external-hook world. The only way out of the built-in world is the
    freshness_auditor_world marker. Pinned by
    test_builtin_world_pin_survives_test_local_monkeypatch_undo."""
    if request.node.get_closest_marker("freshness_auditor_world") is not None:
        return
    mp = pytest.MonkeyPatch()
    mp.setattr(gh, "HAS_FRESHNESS_AUDITOR", False)
    request.addfinalizer(mp.undo)
