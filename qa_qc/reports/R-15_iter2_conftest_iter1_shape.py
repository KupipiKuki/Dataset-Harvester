"""SCRATCH ONLY -- reconstruction of the iteration-1 conftest pin shape.

Auditor RC1 (iteration 2) rejected the iteration-1 conftest because the
pin was held by the SHARED function-scoped `monkeypatch` fixture: any test
that calls its own monkeypatch.undo() released the pin together with its
own patches.  This file reconstructs exactly that shape so the new
iteration-2 regression test can be run against it.
"""

import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import gemma_dataset_harvester as gh  # noqa: E402


def pytest_configure(config: pytest.Config) -> None:
    config.addinivalue_line(
        "markers",
        "freshness_auditor_world: this test deliberately exercises the "
        "external dataset_freshness_auditor world (conftest skips its "
        "built-in-world flag pin; the test injects its own doubles).",
    )


@pytest.fixture(autouse=True)
def _pin_builtin_freshness_world(request: pytest.FixtureRequest, monkeypatch):
    """ITERATION-1 SHAPE: the pin lives on the SHARED monkeypatch fixture."""
    if request.node.get_closest_marker("freshness_auditor_world") is not None:
        return
    monkeypatch.setattr(gh, "HAS_FRESHNESS_AUDITOR", False)