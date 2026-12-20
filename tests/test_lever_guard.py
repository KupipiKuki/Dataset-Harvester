"""Regression tests for LEVER-GUARD-1 (one-action lever guard + FLAG-1/2/3
micro-fixes; handoff handoffs/LEVER-GUARD-1_coder_handoff.md, criteria L1-L4).

The TOMB-1 auditor finding 2 defect class: run()'s action branches return or
fall through, so a second action lever was silently DROPPED (--open-request X
--defer-source org/x -> rc 0, the defer never ran) or silently COMPOSED
(--open-request X --clear-request Y -> both fired in the recovery block);
harvest-mode knobs and dead scoping/input modifiers were silently ignored
with action levers.

Coverage map (mirrors the criteria):
- L1  the action set is pinned; two or more actions refuse in the PRE-WORK
      window: bounded single-line ValueError naming the flags, nothing
      executed (no config read, no DB file, no lock file - proven by running
      against a config path that does not exist).
- L2  --workers/--timeout/--no-schema-cache/--kaggle-config/--discovery-config
      refuse with ANY action lever (message names knob + action and keeps the
      "harvest-mode flag" substring); explicit values EQUAL to the shipped
      defaults still refuse (_SuppliedFlagAction presence tracking); harvest
      mode keeps all knobs working.
- L3  dead modifiers refuse (dataset/retire-note/retired-by/defer-note/
      deferred-by/decision*/decided-by/decision-split/category per the
      consumption map; --category refused with the non-consuming levers,
      allowed with the consuming ones).
- L4  the preserve list stays green end-to-end.
- L6  the duplicate-report dual shape: PATH + --defer-source is NOT two
      actions; defer + BARE keeps its exact DEFER-UNVERIFIED-1 message.
- ordering pins against the pre-existing guards (workers<1, threshold range,
  PATH-without-defer, malformed request ids).

All fixtures are crafted under tmp_path; refusals run against a NONEXISTENT
--config so any file read would fail loudly before the guard's message.
"""

import argparse
import json
import sys
from pathlib import Path
from typing import Any, Dict, List

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import gemma_dataset_harvester as gh

REQ_A = "REQ-2026-12-12-001"
REQ_B = "REQ-2026-12-12-002"


# ---------------------------------------------------------------- fixtures


def _cfg(tmp_path: Path) -> Dict[str, Path]:
    """Craft a minimal valid config whose output dir / state DB / lock DO NOT
    exist yet: refusals must leave all three absent (nothing executed)."""
    out_root = tmp_path / "out"
    db_path = tmp_path / "state.db"
    cfg_path = tmp_path / "cfg.yaml"
    cfg_path.write_text(
        json.dumps({
            "harvester": {
                "top_k": 5,
                "max_samples_per_dataset": 50,
                "eval_holdout_ratio": 0.1,
                "output_dir": out_root.as_posix(),
                "state_db": db_path.as_posix(),
                "local_llm": {
                    "model": "m",
                    "base_url": "http://127.0.0.1:1/v1",
                    "api_key": "k",
                },
                "license_allowlist": ["mit"],
            },
            "categories": {
                "caps": {"search_query": "c", "modality": "text"},
            },
        }),
        encoding="utf-8",
        newline="\n",
    )
    return {"cfg": cfg_path, "out": out_root, "db": db_path}


def _nothing_executed(paths: Dict[str, Path]) -> None:
    assert not paths["db"].exists()
    assert not Path(str(paths["db"]) + ".lock").exists()
    assert not paths["out"].exists()


def _assert_single_line_bounded(exc: ValueError) -> str:
    msg = str(exc)
    assert "\n" not in msg and "\r" not in msg
    assert len(msg) < 500  # bounded (the module's single-line discipline)
    return msg


# ================================================= L1: the action set


ALL_ACTIONS = [
    "--revise", "--recover", "--clear-schema-cache", "--list-deadletters",
    "--open-request", "--clear-request", "--list-requests", "--unlock",
    "--export-check", "--decide-license", "--decide-split-role",
    "--retire-source", "--defer-source", "--duplicate-report",
    "--release-build", "--release-gate",
]


def test_action_set_pinned():
    """L1: the ACTION lever set is exactly the sixteen flags (handoff §2 +
    DBF-G4-RELEASE-GATE additive release levers)."""
    assert list(gh._ACTION_LEVERS) == ALL_ACTIONS


def test_modifier_consumption_map_pinned():
    """L3: the modifier consumption map is pinned verbatim (the report's
    enumeration; a silent drift here is the silent-ignore defect class)."""
    assert gh._LEVER_MODIFIER_CONSUMERS == {
        "--category": {
            "--revise", "--recover", "--clear-schema-cache",
            "--list-deadletters", "--export-check", "--decide-license",
            "--retire-source", "--defer-source", "--duplicate-report",
        },
        "--dataset": {"--clear-schema-cache"},
        "--retire-note": {"--retire-source"},
        "--retired-by": {"--retire-source"},
        "--defer-note": {"--defer-source"},
        "--deferred-by": {"--defer-source"},
        "--decision": {"--decide-license", "--decide-split-role"},
        "--decision-sha": {"--decide-license"},
        "--decision-note": {"--decide-license", "--decide-split-role"},
        "--decided-by": {"--decide-license", "--decide-split-role"},
        "--decision-split": {"--decide-split-role"},
        "--duplicate-threshold": {"--duplicate-report"},
    }
    assert gh._LEVER_HARVEST_MODIFIERS == {"--category"}


def _ns(**overrides: Any) -> argparse.Namespace:
    """A run()-shaped namespace at the argparse defaults (no lever, nothing
    supplied) with the given overrides - for the pure guard unit probes."""
    base: Dict[str, Any] = {
        "revise": False, "recover": None, "clear_schema_cache": False,
        "list_deadletters": False, "open_request": None, "clear_request": None,
        "list_requests": False, "unlock": False, "export_check": False,
        "decide_license": None, "decide_split_role": None,
        "retire_source": None, "defer_source": None, "duplicate_report": None,
        "category": None, "dataset": None, "retire_note": None,
        "retired_by": None, "defer_note": None, "deferred_by": None,
        "decision": None, "decision_sha": None, "decision_note": None,
        "decided_by": None, "decision_split": None,
        "release_build": None, "release_gate": None,
        "duplicate_threshold": gh.DUP_THRESHOLD_DEFAULT,
        "workers": gh.DEFAULT_HARVEST_WORKERS, "timeout": gh.GEMMA_TIMEOUT_SECONDS,
        "no_schema_cache": False, "kaggle_config": None, "discovery_config": None,
        "_supplied_flags": set(),
    }
    base.update(overrides)
    return argparse.Namespace(**base)


def test_active_levers_bare_vs_path_shape():
    """L1/L6 unit: bare --duplicate-report (True) IS an action; a PATH (str)
    is not; the PATH+defer pair is therefore a single action."""
    assert gh._active_action_levers(_ns(duplicate_report=True)) == [
        "--duplicate-report"
    ]
    assert gh._active_action_levers(_ns(duplicate_report="/x/y.json")) == []
    assert gh._active_action_levers(
        _ns(defer_source="org/x", duplicate_report="/x/y.json")
    ) == ["--defer-source"]
    # every single action is recognized
    single = {
        "--revise": _ns(revise=True), "--recover": _ns(recover="org/x"),
        "--clear-schema-cache": _ns(clear_schema_cache=True),
        "--list-deadletters": _ns(list_deadletters=True),
        "--open-request": _ns(open_request=REQ_A),
        "--clear-request": _ns(clear_request=REQ_A),
        "--list-requests": _ns(list_requests=True), "--unlock": _ns(unlock=True),
        "--export-check": _ns(export_check=True),
        "--decide-license": _ns(decide_license="org/x"),
        "--decide-split-role": _ns(decide_split_role="org/x"),
        "--retire-source": _ns(retire_source="org/x"),
        "--defer-source": _ns(defer_source="org/x"),
        "--release-build": _ns(release_build="spec.json"),
        "--release-gate": _ns(release_gate="spec.json"),
    }
    for name, ns in single.items():
        assert gh._active_action_levers(ns) == [name], name


# ================================================= L1: multi-action refusal


MULTI = [
    ["--open-request", REQ_A, "--defer-source", "org/x", "--defer-note", "n",
     "--deferred-by", "b"],                                            # probe 1
    ["--open-request", REQ_A, "--clear-request", REQ_B],               # probe 2
    ["--revise", "--duplicate-report"],                                # L5
    ["--revise", "--recover", "org/x"],
    ["--unlock", "--list-deadletters"],
    ["--export-check", "--duplicate-report"],
    ["--clear-schema-cache", "--retire-source", "org/x", "--retire-note",
     "n", "--retired-by", "b"],
    ["--list-requests", "--export-check", "--recover", "org/x"],       # three
    ["--decide-license", "org/x", "--decision", "allow", "--decide-split-role",
     "org/x", "--decision-split", "train"],
]


@pytest.mark.parametrize("argv", MULTI)
def test_multi_action_refuses_pre_work_nothing_executed(tmp_path, argv):
    """L1: two or more ACTION levers -> bounded single-line ValueError naming
    EVERY conflicting flag, before the config read (the path does not exist),
    with no DB file, no lock file and no output tree."""
    paths = _cfg(tmp_path)
    missing_cfg = tmp_path / "no_such_config.yaml"
    with pytest.raises(ValueError) as excinfo:
        gh.run(["--config", str(missing_cfg)] + argv)
    msg = _assert_single_line_bounded(excinfo.value)
    assert "one action lever" in msg
    for token in argv:
        if token in ALL_ACTIONS:
            assert token in msg, (token, msg)
    _nothing_executed(paths)


def test_defer_bare_duplicate_report_keeps_its_message(tmp_path):
    """L6: --defer-source + BARE --duplicate-report keeps the exact
    DEFER-UNVERIFIED-1 wording ("takes a PATH with --duplicate-report ..."),
    now raised even earlier (pre-work); nothing executed."""
    paths = _cfg(tmp_path)
    with pytest.raises(ValueError) as excinfo:
        gh.run(["--config", str(tmp_path / "no_such.yaml"),
                "--defer-source", "org/x", "--defer-note", "n",
                "--deferred-by", "b", "--duplicate-report"])
    msg = _assert_single_line_bounded(excinfo.value)
    assert "PATH" in msg and "not an input" in msg
    _nothing_executed(paths)


def test_path_shape_is_not_two_actions(tmp_path):
    """L6/L1: PATH + --defer-source is ONE action - the guard must NOT raise
    the lever error (the run proceeds and fails later on the nonexistent
    config file, proving both pass-through and pre-work ordering)."""
    with pytest.raises(FileNotFoundError):
        gh.run(["--config", str(tmp_path / "no_such.yaml"),
                "--defer-source", "org/x", "--defer-note", "n",
                "--deferred-by", "b", "--duplicate-report", "report.json"])


# ================================================= L2: harvest knobs


KNOB_ARGVS = [
    ["--workers", "2"], ["--workers", "1"], ["--timeout", "5"],
    ["--no-schema-cache"], ["--kaggle-config", "missing_kaggle.yaml"],
    ["--discovery-config", "missing_disc.yaml"],
]
ACTION_ARGVS = [
    ["--list-requests"], ["--unlock"], ["--recover", "org/x"], ["--revise"],
    ["--export-check"], ["--clear-schema-cache"],
    ["--open-request", REQ_A], ["--duplicate-report"],
]


@pytest.mark.parametrize("knob", KNOB_ARGVS)
@pytest.mark.parametrize("action", ACTION_ARGVS)
def test_harvest_knob_with_action_refuses(tmp_path, knob, action):
    """L2: every harvest knob with any action lever -> loud pre-work refusal
    naming the knob AND the action, keeping the "harvest-mode flag"
    substring; nothing executed (the config never opens, so the missing
    kaggle/discovery files are never touched)."""
    paths = _cfg(tmp_path)
    with pytest.raises(ValueError) as excinfo:
        gh.run(["--config", str(tmp_path / "no_such.yaml")] + action + knob)
    msg = _assert_single_line_bounded(excinfo.value)
    assert "harvest-mode flag" in msg
    assert knob[0] in msg
    assert action[0] in msg
    _nothing_executed(paths)


@pytest.mark.parametrize("argv", [
    ["--list-requests", "--workers", "1"],   # == DEFAULT_HARVEST_WORKERS
    ["--export-check", "--timeout", "60"],   # == GEMMA_TIMEOUT_SECONDS
    ["--unlock", "--duplicate-threshold", "0.9"],  # == DUP_THRESHOLD_DEFAULT
])
def test_explicit_default_valued_flags_still_refuse(tmp_path, argv):
    """L2/L3 presence: values EQUAL to the shipped defaults are still
    EXPLICITLY supplied flags - _SuppliedFlagAction tracks presence, not
    value drift (the TOMB-1 auditor probe --list-requests --workers 1)."""
    paths = _cfg(tmp_path)
    with pytest.raises(ValueError) as excinfo:
        gh.run(["--config", str(tmp_path / "no_such.yaml")] + argv)
    _assert_single_line_bounded(excinfo.value)
    _nothing_executed(paths)


# ================================================= L3: dead modifiers


DEAD_WITH_ACTION = [
    # (action argv, dead modifier argv)
    ["--revise", "--dataset", "org/x"],
    ["--recover", "org/x", "--dataset", "org/y"],
    ["--list-deadletters", "--dataset", "org/y"],
    ["--open-request", REQ_A, "--dataset", "org/y"],
    ["--defer-source", "org/x", "--defer-note", "n", "--deferred-by", "b",
     "--retire-note", "gone"],
    ["--retire-source", "org/x", "--retire-note", "n", "--retired-by", "b",
     "--defer-note", "later"],
    ["--list-requests", "--decision", "allow"],
    ["--export-check", "--decision-sha", "abc123"],
    ["--clear-schema-cache", "--decision-note", "n"],
    ["--revise", "--decided-by", "ops"],
    ["--decide-license", "org/x", "--decision", "allow", "--decision-split",
     "train"],
    ["--recover", "org/x", "--category", "caps", "--decision", "allow"],
    ["--open-request", REQ_A, "--category", "caps"],
    ["--clear-request", REQ_A, "--category", "caps"],
    ["--list-requests", "--category", "caps"],
    ["--unlock", "--category", "caps"],
    ["--decide-split-role", "org/x", "--decision", "allow", "--decision-split",
     "train", "--category", "caps"],
    ["--decide-split-role", "org/x", "--decision", "allow", "--decision-split",
     "train", "--decision-sha", "abc123"],
    ["--list-requests", "--duplicate-threshold", "0.5"],
    ["--defer-source", "org/x", "--defer-note", "n", "--deferred-by", "b",
     "--duplicate-report", "r.json", "--duplicate-threshold", "0.5"],
]


@pytest.mark.parametrize("argv", DEAD_WITH_ACTION)
def test_dead_modifier_with_action_refuses(tmp_path, argv):
    """L3: a scoping/input modifier the chosen action never reads -> loud
    pre-work refusal naming modifier + action + the owning lever; nothing
    executed."""
    paths = _cfg(tmp_path)
    with pytest.raises(ValueError) as excinfo:
        gh.run(["--config", str(tmp_path / "no_such.yaml")] + argv)
    msg = _assert_single_line_bounded(excinfo.value)
    assert "consumed" in msg
    _nothing_executed(paths)


DEAD_IN_HARVEST = [
    ["--dataset", "org/x"],
    ["--retire-note", "n"],
    ["--retired-by", "ops"],
    ["--defer-note", "n"],
    ["--deferred-by", "ops"],
    ["--decision", "allow"],
    ["--decision-sha", "abc"],
    ["--decision-note", "n"],
    ["--decided-by", "ops"],
    ["--decision-split", "train"],
    ["--duplicate-threshold", "0.5"],
]


@pytest.mark.parametrize("argv", DEAD_IN_HARVEST)
def test_dead_modifier_in_harvest_refuses(tmp_path, argv):
    """L3: dead modifiers refuse with NO action either (harvest ignores them
    too - "--dataset without --clear-schema-cache" etc.); the message names
    the owning lever. --category is NOT dead in harvest (L4 preserve)."""
    paths = _cfg(tmp_path)
    with pytest.raises(ValueError) as excinfo:
        gh.run(["--config", str(tmp_path / "no_such.yaml")] + argv)
    msg = _assert_single_line_bounded(excinfo.value)
    assert "consumed" in msg
    _nothing_executed(paths)


def test_harvest_category_not_dead(tmp_path):
    """L3/L4: --category IS consumed by harvest mode - no lever-guard raise
    (the run proceeds to the config read and fails there)."""
    with pytest.raises(FileNotFoundError):
        gh.run(["--config", str(tmp_path / "no_such.yaml"), "--category",
                "caps"])


# ================================================= L4 preserve (unit)


PRESERVE_NS = [
    _ns(recover="org/x", category="caps"),
    _ns(clear_schema_cache=True, dataset="org/x", category="caps"),
    _ns(defer_source="org/x", defer_note="n", deferred_by="b", category="caps",
        duplicate_report="r.json"),
    _ns(defer_source="org/x", defer_note="n", deferred_by="b"),  # sweep
    _ns(retire_source="org/x", retire_note="n", retired_by="b", category="caps"),
    _ns(duplicate_report=True, category="caps", duplicate_threshold=0.95,
        _supplied_flags={"duplicate_threshold"}),
    _ns(revise=True, category="caps"),
    _ns(workers=4, timeout=12.5, no_schema_cache=True, kaggle_config="k.yaml",
        discovery_config="d.yaml", category="caps",
        _supplied_flags={"workers", "timeout"}),
    _ns(decide_license="org/x", decision="allow", decided_by="ops",
        decision_note="n", decision_sha="sha", category="caps"),
    _ns(decide_split_role="org/x", decision="allow", decision_split="filedata",
        decision_note="n", decided_by="ops"),
    _ns(list_deadletters=True, category="caps"),
    _ns(export_check=True, category="caps"),
    _ns(list_requests=True),
    _ns(unlock=True),
    _ns(),  # plain harvest
]


@pytest.mark.parametrize("ns", PRESERVE_NS)
def test_preserve_list_passes_the_guard(ns):
    """L4: every preserved combination is legal for the guard (returns None)."""
    assert gh._lever_guard(ns) is None


# ================================================= L4 preserve (integration)


def test_preserve_recover_and_clear_schema_cache_and_deadletters(tmp_path):
    """L4 real-state legs: recover+category, clear-schema-cache+dataset+
    category and list-deadletters+category all run (exit 0) against a fresh
    empty state DB - the guard lets them through unchanged."""
    paths = _cfg(tmp_path)
    cfg = ["--config", str(paths["cfg"])]
    assert gh.run(cfg + ["--recover", "org/none", "--category", "caps"]) == 0
    assert gh.run(cfg + ["--clear-schema-cache", "--dataset", "org/none",
                         "--category", "caps"]) == 0
    assert gh.run(cfg + ["--list-deadletters", "--category", "caps"]) == 0
    assert paths["db"].exists()  # the actions ran (state DB created)


def test_preserve_list_requests_and_unlock(tmp_path):
    """L4 + fence: --list-requests alone still runs lock-FREE (TOMB-1 T5) and
    --unlock alone still exits 0."""
    paths = _cfg(tmp_path)
    cfg = ["--config", str(paths["cfg"])]
    assert gh.run(cfg + ["--list-requests"]) == 0
    assert not Path(str(paths["db"]) + ".lock").exists()  # never took the lock
    assert gh.run(cfg + ["--unlock"]) == 0


def test_preserve_revise_with_category(tmp_path, monkeypatch):
    """L4: revise+category keeps working (revise_category spied; manifest
    still written; the L5 pair --revise --duplicate-report refuses instead).
    """
    paths = _cfg(tmp_path)
    monkeypatch.setattr(
        gh, "revise_category",
        lambda cat, global_cfg, state_db: {"category": cat, "drained": 0},
    )
    assert gh.run(["--config", str(paths["cfg"]), "--revise", "--category",
                   "caps"]) == 0
    assert (paths["out"] / "harvest_manifest.json").exists()


def test_preserve_action_helpers_receive_their_inputs(tmp_path, monkeypatch):
    """L4: every action helper still gets invoked for its legal modifier
    combinations (sentinels prove the guard passed them through, in run()'s
    dispatch order, with their target_cats scoping)."""
    paths = _cfg(tmp_path)
    cfg = ["--config", str(paths["cfg"])]
    seen: List[Any] = []

    def _spy(name, rc):
        def _f(args, global_cfg, target_cats):
            seen.append((name, args, list(target_cats)))
            return rc
        return _f

    monkeypatch.setattr(gh, "_run_decide_license", _spy("lic", 7))
    monkeypatch.setattr(gh, "_run_decide_split_role", _spy("split", 8))
    monkeypatch.setattr(gh, "_run_retire_source", _spy("retire", 6))
    monkeypatch.setattr(gh, "_run_defer_source", _spy("defer", 5))
    monkeypatch.setattr(gh, "_run_export_check", _spy("export", 4))
    monkeypatch.setattr(gh, "_run_duplicate_report", _spy("dup", 3))
    assert gh.run(cfg + ["--decide-license", "org/x", "--decision", "allow",
                         "--decided-by", "ops", "--decision-note", "n",
                         "--decision-sha", "sha", "--category", "caps"]) == 7
    assert gh.run(cfg + ["--decide-split-role", "org/x", "--decision",
                         "allow", "--decision-split", "filedata"]) == 8
    assert gh.run(cfg + ["--retire-source", "org/x", "--retire-note", "gone",
                         "--retired-by", "ops", "--category", "caps"]) == 6
    assert gh.run(cfg + ["--defer-source", "org/x", "--defer-note", "later",
                         "--deferred-by", "ops", "--category", "caps",
                         "--duplicate-report", "report.json"]) == 5
    assert gh.run(cfg + ["--export-check", "--category", "caps"]) == 4
    assert gh.run(cfg + ["--duplicate-report", "--category", "caps",
                         "--duplicate-threshold", "0.95"]) == 3
    assert [name for name, _, _ in seen] == ["lic", "split", "retire",
                                             "defer", "export", "dup"]
    for name, args, target_cats in seen:
        assert target_cats == ["caps"], name  # the config's only category
    # the PATH shape reached _run_defer_source as an input, not an action:
    defer_args = seen[3][1]
    assert defer_args.duplicate_report == "report.json"
    assert gh._active_action_levers(defer_args) == ["--defer-source"]


def test_preserve_harvest_knobs_still_consumed(tmp_path, monkeypatch):
    """L2/L4: harvest mode keeps ALL knobs working - --workers/--timeout
    reach RUN_PARALLEL_SETTINGS and the manifest, --no-schema-cache flips
    the cache seam, --category scopes the run. (kaggle/discovery loaders
    are exercised by their own suites; here the guard only has to pass.)"""
    paths = _cfg(tmp_path)
    monkeypatch.setattr(gh, "HfApi", lambda *a, **k: object())

    def _fake_harvest(cat, cat_cfg, global_cfg, api, state_db, **kwargs):
        return {"category": cat, "datasets_processed": 0,
                "discovery_errors": []}

    monkeypatch.setattr(gh, "harvest_category", _fake_harvest)
    assert gh.run(["--config", str(paths["cfg"]), "--category", "caps",
                   "--workers", "3", "--timeout", "9.5",
                   "--no-schema-cache"]) == 0
    assert gh.RUN_PARALLEL_SETTINGS["workers"] == 3
    assert gh.RUN_PARALLEL_SETTINGS["llm_timeout"] == 9.5
    manifest = json.loads(
        (paths["out"] / "harvest_manifest.json").read_text(encoding="utf-8"))
    assert manifest["run"]["workers"] == 3
    assert manifest["run"]["llm_timeout"] == 9.5


# ================================================= existing guard ordering


def test_workers_range_guard_still_first(tmp_path):
    """L4 preserve: --workers < 1 keeps its own message even combined with
    an action (the R-14 scalar guard runs before the lever guard)."""
    paths = _cfg(tmp_path)
    with pytest.raises(ValueError, match="must be an integer >= 1"):
        gh.run(["--config", str(tmp_path / "no_such.yaml"), "--list-requests",
                "--workers", "0"])
    _nothing_executed(paths)


def test_timeout_range_guard_still_first(tmp_path):
    paths = _cfg(tmp_path)
    with pytest.raises(ValueError, match="positive number"):
        gh.run(["--config", str(tmp_path / "no_such.yaml"), "--recover",
                "org/x", "--timeout", "0"])
    _nothing_executed(paths)


def test_threshold_range_guard_still_first(tmp_path):
    """L4 preserve: bare --duplicate-report consumes --duplicate-threshold,
    so the lever guard is silent and the (0, 1] range guard keeps its
    message."""
    paths = _cfg(tmp_path)
    with pytest.raises(ValueError, match=r"--duplicate-threshold must be in"):
        gh.run(["--config", str(tmp_path / "no_such.yaml"),
                "--duplicate-report", "--duplicate-threshold", "2.0"])
    _nothing_executed(paths)


def test_path_without_defer_guard_still_first(tmp_path):
    """L4/L6 preserve: a --duplicate-report PATH with no --defer-source
    keeps the DEFER-UNVERIFIED-1 PATH-without-defer refusal (it runs before
    the lever guard), even alongside another action lever."""
    paths = _cfg(tmp_path)
    with pytest.raises(ValueError) as excinfo:
        gh.run(["--config", str(tmp_path / "no_such.yaml"), "--recover",
                "org/x", "--duplicate-report", "report.json"])
    assert "DUP-CHECK-1 input" in str(excinfo.value)
    _nothing_executed(paths)


def test_malformed_request_id_guard_still_first(tmp_path):
    """L4 preserve: malformed request ids keep their pattern refusal (it
    runs before the lever guard) even when a second action accompanies."""
    paths = _cfg(tmp_path)
    with pytest.raises(ValueError) as excinfo:
        gh.run(["--config", str(tmp_path / "no_such.yaml"),
                "--open-request", "not-a-req", "--clear-request", REQ_B])
    assert "not a valid request id" in str(excinfo.value)
    _nothing_executed(paths)


# ================================================ DBF-G4-RELEASE-GATE levers


RELEASE_REFUSALS = [
    # two release levers together
    ["--release-build", "spec.json", "--release-gate", "spec.json"],
    # release lever + another action lever
    ["--release-build", "spec.json", "--export-check"],
    ["--release-gate", "spec.json", "--recover", "org/x"],
    ["--release-build", "spec.json", "--list-requests"],
    # harvest knobs with a release lever (L2)
    ["--release-build", "spec.json", "--workers", "2"],
    ["--release-gate", "spec.json", "--timeout", "5"],
    ["--release-gate", "spec.json", "--no-schema-cache"],
    # dead scoping/input modifiers (the release levers consume none)
    ["--release-build", "spec.json", "--category", "caps"],
    ["--release-gate", "spec.json", "--dataset", "org/x"],
    ["--release-build", "spec.json", "--decision", "allow"],
    ["--release-gate", "spec.json", "--defer-note", "n"],
]


@pytest.mark.parametrize("argv", RELEASE_REFUSALS)
def test_release_lever_refusals_pre_work_nothing_executed(tmp_path, argv):
    """DBF-G4 E1: the two release levers are standalone ACTION levers —
    combined with each other, any other action, any harvest knob or any
    scoping/input modifier they refuse with the bounded single-line
    pre-work ValueError (the config is never read: the path does not
    exist), nothing executed."""
    paths = _cfg(tmp_path)
    with pytest.raises(ValueError) as excinfo:
        gh.run(["--config", str(tmp_path / "no_such.yaml")] + argv)
    msg = _assert_single_line_bounded(excinfo.value)
    assert "--release-" in msg or "release" in " ".join(argv)
    assert ("one action lever" in msg or "harvest-mode flag" in msg
            or "consumed" in msg)
    _nothing_executed(paths)


def test_release_gate_passes_guard_and_fails_on_spec_before_config(tmp_path):
    """DBF-G4 E1 ordering: a LONE --release-gate passes the lever guard
    and dispatches BEFORE the --config read — the run fails on the
    missing SPEC file (bounded ValueError), not on the equally missing
    config (no FileNotFoundError), proving no config read happens."""
    paths = _cfg(tmp_path)
    with pytest.raises(ValueError) as excinfo:
        gh.run(["--config", str(tmp_path / "no_such.yaml"),
                "--release-gate", str(tmp_path / "no_such_spec.json")])
    msg = _assert_single_line_bounded(excinfo.value)
    assert "release spec not found" in msg
    _nothing_executed(paths)


def test_release_build_passes_guard_and_fails_on_spec_before_config(tmp_path):
    """DBF-G4 E1 ordering: same pre-config dispatch pin for
    --release-build."""
    paths = _cfg(tmp_path)
    with pytest.raises(ValueError) as excinfo:
        gh.run(["--config", str(tmp_path / "no_such.yaml"),
                "--release-build", str(tmp_path / "no_such_spec.json")])
    msg = _assert_single_line_bounded(excinfo.value)
    assert "release spec not found" in msg
    _nothing_executed(paths)
