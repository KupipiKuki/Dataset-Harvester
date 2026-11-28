"""SCRATCH ONLY -- QAQC adversarial scenarios for the iteration-2 conftest pin.

None of these live in the repo; they exist only to probe whether the
dedicated-MonkeyPatch pin can be released, and whether fixture-finalizer
ordering can leak a wrong flag value into the next test.
"""

import pytest

import gemma_dataset_harvester as gh

# Captured at COLLECTION (import) time: the genuine import-time flag value.
IMPORT_TIME = gh.HAS_FRESHNESS_AUDITOR

SENTINEL = "qaqc-sentinel"

MENTION = {"full_code": 'def g():\n    """Note: np.bool was removed."""\n    return 1\n'}


def test_a_pin_survives_test_local_undo_midtest(monkeypatch):
    """The shipped regression's scenario, plus a behavioural read."""
    monkeypatch.setattr(gh, "HAS_FRESHNESS_AUDITOR", SENTINEL, raising=False)
    monkeypatch.undo()
    assert gh.HAS_FRESHNESS_AUDITOR is False
    assert gh.check_freshness(MENTION, "python") == (True, [])


def test_b_undo_without_any_setattr_keeps_pin(monkeypatch):
    monkeypatch.undo()
    monkeypatch.undo()
    assert gh.HAS_FRESHNESS_AUDITOR is False


def test_c_own_monkeypatch_context_keeps_pin():
    with pytest.MonkeyPatch.context() as mp:
        mp.setattr(gh, "HAS_FRESHNESS_AUDITOR", SENTINEL, raising=False)
        assert gh.HAS_FRESHNESS_AUDITOR == SENTINEL
    assert gh.HAS_FRESHNESS_AUDITOR is False


def test_d_local_override_wins_during_the_test(monkeypatch):
    monkeypatch.setattr(gh, "HAS_FRESHNESS_AUDITOR", True)
    assert gh.HAS_FRESHNESS_AUDITOR is True


@pytest.mark.freshness_auditor_world
def test_e_marked_after_overriding_test_sees_import_time_value():
    """Teardown-ordering probe: if the pin's finalizer ran BEFORE the
    test-local monkeypatch teardown, the local undo would restore the
    PINNED value (False) and leak it into this marked test."""
    assert gh.HAS_FRESHNESS_AUDITOR is IMPORT_TIME, (
        f"flag leaked: {gh.HAS_FRESHNESS_AUDITOR!r} != import-time {IMPORT_TIME!r}"
    )


@pytest.mark.freshness_auditor_world
def test_f_marked_after_undo_test_sees_import_time_value():
    assert gh.HAS_FRESHNESS_AUDITOR is IMPORT_TIME, (
        f"flag leaked: {gh.HAS_FRESHNESS_AUDITOR!r} != import-time {IMPORT_TIME!r}"
    )


def test_g_undo_at_end_of_test_then_pin_holds_for_next(monkeypatch):
    monkeypatch.setattr(gh, "HAS_FRESHNESS_AUDITOR", SENTINEL, raising=False)
    monkeypatch.undo()
    assert gh.HAS_FRESHNESS_AUDITOR is False


@pytest.mark.freshness_auditor_world
def test_h_marked_after_end_of_test_undo_sees_import_time_value():
    assert gh.HAS_FRESHNESS_AUDITOR is IMPORT_TIME, (
        f"flag leaked: {gh.HAS_FRESHNESS_AUDITOR!r} != import-time {IMPORT_TIME!r}"
    )