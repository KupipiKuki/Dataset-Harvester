"""Regression tests for LIVE-5 (post-closure live work item).

LIVE-5 (LIVE_WORK_PLAN.md row LIVE-5; live/LIVE_RUN_NOTES.md 2026-11-30
finding "`LOAD_ERROR` is dominated by `Bad split` (92 datasets)"): the
loader requested split="train" unconditionally at BOTH stream-open sites
(the R-14 preview worker and the coordinator's post-verdict bulk open),
so a readable dataset exposing a different split name — or requiring a
config — load-errored: physics 24, chemistry 24, biology 29, electrical
15 "Bad split" rows, plus 7 "Config name is missing", in the 2026-11-30
QA passes (15,548 records kept, 92 lost to this alone).

The fix: both open sites go through ONE `_open_dataset_stream` choke
point which, on a "Bad split" / "Config name is missing" error, consults
the optional `get_dataset_split_names` / `get_dataset_config_names`
module seams and retries ONCE per fallback class (split first, then
config; three opens total) with the first available name. The resolved
choice is adopted onto the plan item on the coordinator thread and
recorded in schema_json as an INFORMATIONAL signal — "split" on every
accepted-verdict and EMPTY_DATASET recording, "config" only when one was
chosen, NEVER on LOAD_ERROR (its bounded error detail stands). No new
status: the taxonomy stays frozen at 11 and LOAD_ERROR keeps its exact
semantics when no fallback resolves.

Pinned here (tests 1-15): the two fallback choosers' preference/order
contract, the bad-split and config-missing end-to-end recoveries (preview
AND bulk), the full config-then-split chain, the four degradation shapes
(no fallback / failing retry / missing seam / raising seam) all landing
on the unchanged LOAD_ERROR with the correct error detail, the healthy
"train" path making no seam call and passing no `name` kwarg, the bulk
open reusing the preview-resolved split without re-running the fallback,
the bounded three-attempt ceiling, the EMPTY_DATASET recording surface,
and the no-status/taxonomy-change rule — plus the config-aware
split-seam pin (`test_split_fallback_seam_is_config_aware`, test 15),
which reproduces the real `get_dataset_split_names` contract that RAISES
for a config-set dataset asked without `config_name`.

P0-2 AMENDMENT (remediation report 2026-12-02, pinned in
tests/test_remediation_p0.py): the fallback chooser now REFUSES named
evaluation splits (test/validation/val/dev/eval/evaluate/holdout) — the
mechanism tests below fall back to 'filedata' (a real-world non-train,
non-holdout role) so each pin keeps testing its mechanism, not the old
policy. A test/validation-only dataset records LOAD_ERROR (withheld
from the training corpus) instead of harvesting.

No network access; `datasets` may be installed, but every test
monkeypatches both LIVE-5 seams, so no test reaches the network.
Every test touches a LIVE-5 seam/helper, so the whole file is red on the
pre-fix module (falsified at e5acc9b).
"""

import json
import sys
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import gemma_dataset_harvester as gh
from gemma_dataset_harvester import HarvesterStateDB, harvest_category

# ------------------------------------------------------------ local fixtures
# Mirrored from tests/test_remediation_live4.py / test_remediation_r12.py
# (the suite's mirrored-not-imported convention): the smallest doubles that
# drive discovery through fetch_top_datasets' real machinery and the harvest
# through the phased pipeline.

CODE_A = (
    "def add(a, b):\n"
    "    \"\"\"Add two numbers.\"\"\"\n"
    "    total = a + b\n"
    "    return total\n"
)

VALID_TEXT_MAP = {
    "accept": True,
    "reason": "text column",
    "header_col": None,
    "target_col": "content",
    "test_col": None,
    "is_raw_code_file": False,
}

BAD_SPLIT_ERROR = "Bad split: train. Available splits: ['test']"
CONFIG_MISSING_ERROR = (
    "Config name is missing. Please pick one among the available configs: ['default']"
)


@dataclass
class _DS:
    id: str
    sha: str
    last_modified: str
    gated: bool = False
    license: Any = None
    card_data: Any = None


class _EnrichedAPI:
    """hub-1.x-shaped double: accepts expand, serves every sort."""

    def __init__(self, items: List[_DS]):
        self.items = items

    def list_datasets(self, search: Any = None, sort: Any = None,
                      limit: Any = None, expand: Optional[List[str]] = None) -> List[_DS]:
        return list(self.items)


def _cfg(tmp_path: Path, tag: str) -> Dict[str, Any]:
    return {
        "top_k": 5,
        "max_samples_per_dataset": 50,
        "eval_holdout_ratio": 0.25,
        "output_dir": str(tmp_path / f"out-{tag}"),
        "local_llm": {"model": "gemma3:12b", "base_url": "http://127.0.0.1:1/v1", "api_key": "local"},
    }


def _db(tmp_path: Path, tag: str) -> HarvesterStateDB:
    return HarvesterStateDB(str(tmp_path / f"state-{tag}.db"))


def _payload(db: HarvesterStateDB, ds_id: str, category: str = "physics") -> Dict[str, Any]:
    return json.loads(db.dataset_row(ds_id, category)["schema_json"])


def _patch_llm(monkeypatch: pytest.MonkeyPatch) -> None:
    """Canned Gemma verdict (no network)."""
    monkeypatch.setattr(gh, "ask_gemma_schema_map", lambda **kwargs: dict(VALID_TEXT_MAP))


def _patch_seams(
    monkeypatch: pytest.MonkeyPatch,
    splits: Any = None,
    configs: Any = None,
    split_calls: Optional[Dict[str, int]] = None,
) -> None:
    """Stub the two LIVE-5 module seams (`datasets` may be installed
    in the test environment; monkeypatching these stubs is what keeps
    every test off the network). `splits`/`configs` are the list
    each seam answers, an Exception to raise, or None -> the seam answers
    None. `split_calls` counts split-seam consultations for tests that
    pin HOW OFTEN the fallback machinery ran."""
    def split_seam(ds_id: str, config_name: Optional[str] = None) -> Any:
        # Real-API signature (iteration 2): the module passes
        # config_name=current_config for config-set datasets; these
        # stubs answer the same list either way.
        if split_calls is not None:
            split_calls["n"] += 1
        if isinstance(splits, Exception):
            raise splits
        return list(splits) if splits is not None else None

    def config_seam(ds_id: str) -> Any:
        if isinstance(configs, Exception):
            raise configs
        return list(configs) if configs is not None else None

    monkeypatch.setattr(gh, "hf_get_dataset_split_names", split_seam)
    monkeypatch.setattr(gh, "hf_get_dataset_config_names", config_seam)


# ================================================ (1, 2) the fallback choosers


def test_choose_fallback_split_prefers_train_then_first_non_empty():
    """The split chooser: the loader's canonical default 'train' (or any
    train-role alias) wins when the API lists it (no pointless retry),
    otherwise the FIRST non-empty name in the API's own order (no sorting
    — the hub order is the contract); blank/empty entries are skipped;
    None/empty input -> None ('no fallback available').

    P0-2 (remediation report 2026-12-02) amends the contract: NAMED
    EVALUATION splits (test/validation/val/dev/eval/evaluate/holdout) are
    REFUSED — a dataset whose only splits are held-out names yields None
    (the original error stands -> LOAD_ERROR), so upstream evaluation
    data can never enter the training corpus via the fallback. Unknown
    roles (e.g. 'filedata') stay allowed."""
    choose = gh._choose_fallback_split
    assert choose(["test", "train", "validation"]) == "train"  # preferred anywhere in the order
    assert choose(["filedata"]) == "filedata"                  # unknown role: allowed
    assert choose(["test", "filedata", "validation"]) == "filedata"  # holdout names skipped
    # P0-2: held-out-only split lists refuse the fallback entirely.
    assert choose(["validation", "test"]) is None
    assert choose(["test", "dev", "validation"]) is None
    assert choose(["", "  ", "test"]) is None                  # blanks skipped; test is holdout
    assert choose([]) is None                                  # empty list
    assert choose(None) is None                                # no metadata at all


def test_choose_fallback_config_first_non_empty():
    """The config chooser: FIRST non-empty name in the API's own order
    (there is no canonical config name to prefer), blank entries skipped,
    None/empty input -> None."""
    choose = gh._choose_fallback_config
    assert choose(["squad", "plain_text"]) == "squad"
    assert choose(["", "  ", "default"]) == "default"
    assert choose(["", "   "]) is None
    assert choose([]) is None
    assert choose(None) is None


# ============================== (12) _open_dataset_stream attempt bound


def test_open_dataset_stream_bounded_at_three_attempts(monkeypatch):
    """Unit contract of the retry state machine: at most ONE retry per
    fallback class and THREE opens total. A dataset that answers the
    config fallback's open with a 'Bad split' error gets exactly one
    split retry; when that third open fails too, the LAST exception is
    raised (its text is what LOAD_ERROR will bound)."""
    calls: List[Tuple[Optional[str], str]] = []

    def loader(ds_id: str, name: Optional[str] = None, split: str = "train",
               streaming: bool = True) -> Any:
        calls.append((name, split))
        if name is None:
            raise ValueError(CONFIG_MISSING_ERROR)  # attempt 1
        if split == "train":
            raise ValueError("Bad split: train. Available splits: ['filedata']")  # attempt 2
        raise RuntimeError("transport reset on the third open")  # attempt 3

    # P0-2: the fallback split is a non-holdout name ('filedata', the
    # real-world allowed-role case) — the mechanism pin is unchanged.
    _patch_seams(monkeypatch, splits=["filedata"], configs=["default"])
    with pytest.raises(RuntimeError, match="transport reset on the third open"):
        gh._open_dataset_stream(loader, "org/x")
    assert calls == [(None, "train"), ("default", "train"), ("default", "filedata")]
    assert len(calls) == 3  # hard ceiling: no fourth open


# ================================= (3, 4, 13) the two end-to-end recoveries


def test_bad_split_falls_back_end_to_end(tmp_path, monkeypatch):
    """The LIVE-5 headline shape, under the P0-2 split-role policy: a
    dataset that only exposes a non-train, NON-holdout split
    ('filedata' — the real-world allowed-role case). The preview open
    raises ValueError('Bad split: train...'), the split seam resolves
    'filedata', the retry harvests; the bulk open reuses the resolved
    split directly; the dataset records plain HARVESTED with schema_json
    split='filedata' + split_role='other' (the review flag). The
    test/val-only variant is withheld — pinned in
    test_remediation_p0.py."""
    _patch_llm(monkeypatch)
    calls: List[Tuple[Optional[str], str]] = []

    def loader(ds_id: str, name: Optional[str] = None, split: str = "train",
               streaming: bool = True) -> Any:
        calls.append((name, split))
        if split == "train":
            raise ValueError(BAD_SPLIT_ERROR)
        return iter([{"content": "row one text"}, {"content": "row two text"}])

    _patch_seams(monkeypatch, splits=["filedata"], configs=["default"])
    db = _db(tmp_path, "badsplit")

    res = harvest_category(
        "physics", {"search_query": "q", "modality": "text"},
        _cfg(tmp_path, "badsplit"), _EnrichedAPI([_DS("org/split", "sha1", "2026-01-01")]), db,
        dataset_loader=loader,
    )

    assert res["datasets_harvested"] == 1
    row = db.dataset_row("org/split", "physics")
    assert row["status"] == "HARVESTED"   # recovered, plain HARVESTED — no new status
    payload = _payload(db, "org/split")
    assert payload["split"] == "filedata"  # the recorded choice is the fallback
    assert payload["split_role"] == "other"  # P0-2: the sparse review flag
    assert "config" not in payload        # sparse-flag idiom: no config chosen, no key
    # preview attempt (train, failed) -> preview retry (filedata) -> bulk open (filedata)
    assert calls == [(None, "train"), (None, "filedata"), (None, "filedata")]
    db.close()


def test_config_missing_falls_back_end_to_end(tmp_path, monkeypatch):
    """The 'Config name is missing' class: the first open (no name kwarg)
    answers with the hub's config error, the config seam resolves
    'default', the retry passes name='default' and harvests; the choice
    rides schema_json as split='train' + config='default'."""
    _patch_llm(monkeypatch)
    calls: List[Tuple[Optional[str], str]] = []

    def loader(ds_id: str, name: Optional[str] = None, split: str = "train",
               streaming: bool = True) -> Any:
        calls.append((name, split))
        if name is None:
            raise ValueError(CONFIG_MISSING_ERROR)
        return iter([{"content": "configured row one"}, {"content": "configured row two"}])

    _patch_seams(monkeypatch, splits=["train"], configs=["default"])
    db = _db(tmp_path, "cfgmissing")

    res = harvest_category(
        "physics", {"search_query": "q", "modality": "text"},
        _cfg(tmp_path, "cfgmissing"), _EnrichedAPI([_DS("org/cfg", "sha1", "2026-01-01")]), db,
        dataset_loader=loader,
    )

    assert res["datasets_harvested"] == 1
    row = db.dataset_row("org/cfg", "physics")
    assert row["status"] == "HARVESTED"
    payload = _payload(db, "org/cfg")
    assert payload["config"] == "default"  # the chosen config is recorded
    assert payload["split"] == "train"     # split rides every accepted recording
    # open (no name, failed) -> retry (name='default') -> bulk open reuses it
    assert calls == [(None, "train"), ("default", "train"), ("default", "train")]
    db.close()


def test_full_chain_config_then_split_harvested_records_both(tmp_path, monkeypatch):
    """The live worst case, both classes in one dataset: no name ->
    'Config name is missing' -> retry with the first config -> 'Bad
    split' -> retry with the first split under that config. Three preview
    opens (the hard ceiling), a bulk open that reuses both choices, and
    schema_json carrying split AND config."""
    _patch_llm(monkeypatch)
    calls: List[Tuple[Optional[str], str]] = []

    def loader(ds_id: str, name: Optional[str] = None, split: str = "train",
               streaming: bool = True) -> Any:
        calls.append((name, split))
        if name is None:
            raise ValueError(CONFIG_MISSING_ERROR)     # attempt 1
        if split == "train":
            raise ValueError(BAD_SPLIT_ERROR)          # attempt 2 (name='default')
        return iter([{"content": "chain row one"}, {"content": "chain row two"}])

    _patch_seams(monkeypatch, splits=["filedata"], configs=["default"])
    db = _db(tmp_path, "chain")

    res = harvest_category(
        "physics", {"search_query": "q", "modality": "text"},
        _cfg(tmp_path, "chain"), _EnrichedAPI([_DS("org/chain", "sha1", "2026-01-01")]), db,
        dataset_loader=loader,
    )

    assert res["datasets_harvested"] == 1
    assert db.dataset_row("org/chain", "physics")["status"] == "HARVESTED"
    payload = _payload(db, "org/chain")
    assert payload["split"] == "filedata"
    assert payload["config"] == "default"
    # 3 preview-phase opens (the ceiling) + the bulk open reusing both choices
    assert calls == [
        (None, "train"), ("default", "train"), ("default", "filedata"), ("default", "filedata"),
    ]
    db.close()


def test_split_fallback_seam_is_config_aware(tmp_path, monkeypatch):
    """Iteration-2 QAQC defect (live-verified on vidore/vidore_v3_physics
    and PhysicsWallahAI/JEE-Main-2025-Math): the real
    get_dataset_split_names RAISES `ValueError: Config name is missing.`
    for config-set datasets when asked WITHOUT config_name, so the split
    fallback must pass the config it already resolved — the repo-only
    call degraded every config-set Bad-split dataset back to LOAD_ERROR
    and the task's named second class was never recovered. The full real
    chain, config-aware at step 3: no-name open (config error) -> config
    fallback 'corpus' -> open name='corpus', split='train' (Bad split) ->
    split seam WITH config_name='corpus' -> 'filedata' -> open
    name='corpus', split='filedata' (success). Asserts the seam received
    the config, the record is HARVESTED, schema_json carries
    split='filedata' + config='corpus', and the preview chain stayed
    within 3 opens. (P0-2: the fallback split name is a non-holdout
    role — the config-awareness pin is unchanged.)"""
    _patch_llm(monkeypatch)
    opens: List[Tuple[Optional[str], str]] = []
    split_seam_calls: List[Optional[str]] = []  # the config_name each call received

    def loader(ds_id: str, name: Optional[str] = None, split: str = "train",
               streaming: bool = True) -> Any:
        opens.append((name, split))
        if name is None:
            raise ValueError(
                "Config name is missing. Please pick one among the available "
                "configs: ['corpus']"
            )
        if split == "train":
            raise ValueError("Bad split: train. Available splits: ['filedata']")
        return iter([{"content": "vidore row one"}, {"content": "vidore row two"}])

    def split_seam(ds_id: str, config_name: Optional[str] = None) -> List[str]:
        # The REAL `datasets` API contract: a config-set dataset refuses
        # to enumerate its splits without config_name.
        split_seam_calls.append(config_name)
        if config_name is None:
            raise ValueError("Config name is missing.")
        return ["filedata"]

    monkeypatch.setattr(gh, "hf_get_dataset_split_names", split_seam)
    monkeypatch.setattr(gh, "hf_get_dataset_config_names", lambda ds_id: ["corpus"])
    db = _db(tmp_path, "cfgawaresplit")

    res = harvest_category(
        "physics", {"search_query": "q", "modality": "text"},
        _cfg(tmp_path, "cfgawaresplit"),
        _EnrichedAPI([_DS("org/vidore", "sha1", "2026-01-01")]), db,
        dataset_loader=loader,
    )

    assert res["datasets_harvested"] == 1
    row = db.dataset_row("org/vidore", "physics")
    assert row["status"] == "HARVESTED"
    payload = _payload(db, "org/vidore")
    assert payload["split"] == "filedata"
    assert payload["config"] == "corpus"
    # preview chain: no-name open (config error) -> config-fallback open
    # ('corpus', train -> Bad split) -> config-aware-split open ('corpus',
    # 'filedata' -> success) = exactly 3 opens (the hard ceiling); the bulk
    # open reuses both resolved choices without new fallback work.
    assert opens == [
        (None, "train"), ("corpus", "train"), ("corpus", "filedata"), ("corpus", "filedata"),
    ]
    # the split seam was consulted exactly once — WITH the resolved config
    assert split_seam_calls == ["corpus"]
    db.close()


# =============== (5-8) the four degradation shapes: LOAD_ERROR stands, no crash


def test_no_fallback_available_records_load_error_with_original_detail(tmp_path, monkeypatch):
    """Seam answers with an EMPTY split list (no fallback exists): the
    dataset degrades to the EXACT pre-LIVE-5 outcome — LOAD_ERROR with
    the original 'Bad split' detail — and the category completes."""
    _patch_llm(monkeypatch)

    def loader(ds_id: str, name: Optional[str] = None, split: str = "train",
               streaming: bool = True) -> Any:
        raise ValueError(BAD_SPLIT_ERROR)

    _patch_seams(monkeypatch, splits=[], configs=[])
    db = _db(tmp_path, "nofb")

    res = harvest_category(
        "physics", {"search_query": "q", "modality": "text"},
        _cfg(tmp_path, "nofb"), _EnrichedAPI([_DS("org/nofb", "sha1", "2026-01-01")]), db,
        dataset_loader=loader,
    )

    assert res["datasets_harvested"] == 0  # no crash, no category failure
    row = db.dataset_row("org/nofb", "physics")
    assert row["status"] == "LOAD_ERROR"
    payload = _payload(db, "org/nofb")
    assert payload["error_detail"] == BAD_SPLIT_ERROR  # ORIGINAL detail, byte-for-byte
    assert "split" not in payload and "config" not in payload  # never recorded on LOAD_ERROR
    db.close()


def test_failing_fallback_retry_records_retry_detail(tmp_path, monkeypatch):
    """The fallback retry itself fails (transport dies on the alternate
    split): LOAD_ERROR carries the RETRY's error detail — the last
    exception — not the original 'Bad split' text."""
    _patch_llm(monkeypatch)
    calls: List[str] = []

    def loader(ds_id: str, name: Optional[str] = None, split: str = "train",
               streaming: bool = True) -> Any:
        calls.append(split)
        if split == "train":
            raise ValueError(BAD_SPLIT_ERROR)
        raise RuntimeError("transport reset while streaming filedata split")

    _patch_seams(monkeypatch, splits=["filedata"])
    db = _db(tmp_path, "retryfail")

    res = harvest_category(
        "physics", {"search_query": "q", "modality": "text"},
        _cfg(tmp_path, "retryfail"), _EnrichedAPI([_DS("org/retry", "sha1", "2026-01-01")]), db,
        dataset_loader=loader,
    )

    assert res["datasets_harvested"] == 0
    assert calls == ["train", "filedata"]  # exactly one fallback retry
    row = db.dataset_row("org/retry", "physics")
    assert row["status"] == "LOAD_ERROR"
    payload = _payload(db, "org/retry")
    assert payload["error_detail"] == "transport reset while streaming filedata split"
    assert "Bad split" not in payload["error_detail"]
    db.close()


def test_missing_seam_records_load_error_no_crash(tmp_path, monkeypatch):
    """The no-`datasets`-installed world (not this environment's
    import-time shape; both seams are forced to None here explicitly):
    the fallback cannot run, and the dataset load-errors exactly as
    pre-LIVE-5 — one open attempt, original detail, no crash."""
    _patch_llm(monkeypatch)
    calls: List[str] = []

    def loader(ds_id: str, name: Optional[str] = None, split: str = "train",
               streaming: bool = True) -> Any:
        calls.append(split)
        raise ValueError(BAD_SPLIT_ERROR)

    monkeypatch.setattr(gh, "hf_get_dataset_split_names", None)
    monkeypatch.setattr(gh, "hf_get_dataset_config_names", None)
    db = _db(tmp_path, "noseam")

    res = harvest_category(
        "physics", {"search_query": "q", "modality": "text"},
        _cfg(tmp_path, "noseam"), _EnrichedAPI([_DS("org/noseam", "sha1", "2026-01-01")]), db,
        dataset_loader=loader,
    )

    assert res["datasets_harvested"] == 0
    assert calls == ["train"]  # no retry without a seam
    row = db.dataset_row("org/noseam", "physics")
    assert row["status"] == "LOAD_ERROR"
    assert _payload(db, "org/noseam")["error_detail"] == BAD_SPLIT_ERROR
    db.close()


def test_raising_seam_records_load_error_no_crash(tmp_path, monkeypatch):
    """A seam call that itself raises (Hub outage while listing splits)
    degrades to the ORIGINAL stream error — the metadata lookup is
    best-effort and must never crash the category or mask the real
    failure."""
    _patch_llm(monkeypatch)
    calls: List[str] = []

    def loader(ds_id: str, name: Optional[str] = None, split: str = "train",
               streaming: bool = True) -> Any:
        calls.append(split)
        raise ValueError(BAD_SPLIT_ERROR)

    _patch_seams(monkeypatch, splits=RuntimeError("hub 500 while listing splits"))
    db = _db(tmp_path, "seamraise")

    res = harvest_category(
        "physics", {"search_query": "q", "modality": "text"},
        _cfg(tmp_path, "seamraise"), _EnrichedAPI([_DS("org/seam", "sha1", "2026-01-01")]), db,
        dataset_loader=loader,
    )

    assert res["datasets_harvested"] == 0
    assert calls == ["train"]  # the failed lookup burned no retry
    row = db.dataset_row("org/seam", "physics")
    assert row["status"] == "LOAD_ERROR"
    assert _payload(db, "org/seam")["error_detail"] == BAD_SPLIT_ERROR  # the stream error stands
    db.close()


# ===================== (9, 10) the healthy path and the bulk-open reuse


def test_healthy_train_no_seam_call_no_name_kwarg(tmp_path, monkeypatch):
    """The pre-LIVE-5 healthy path is untouched: a dataset that serves
    'train' never consults either seam, and the loader is called WITHOUT
    a `name` kwarg — proven by a strict-signature double that would
    TypeError on any extra argument. split='train' is recorded."""
    _patch_llm(monkeypatch)

    def loader(ds_id: str, split: str = "train", streaming: bool = True) -> Any:
        # STRICT signature: no `name` parameter at all. Passing
        # name=<cfg> (even name=None) would TypeError here and
        # load-error the dataset.
        assert split == "train"
        return iter([{"content": CODE_A}])

    split_calls: Dict[str, int] = {"n": 0}
    _patch_seams(monkeypatch, splits=["test"], configs=["default"], split_calls=split_calls)
    db = _db(tmp_path, "healthy")

    res = harvest_category(
        "physics", {"search_query": "q", "modality": "text"},
        _cfg(tmp_path, "healthy"), _EnrichedAPI([_DS("org/ok", "sha1", "2026-01-01")]), db,
        dataset_loader=loader,
    )

    assert res["datasets_harvested"] == 1
    assert split_calls["n"] == 0  # no fallback machinery on the happy path
    row = db.dataset_row("org/ok", "physics")
    assert row["status"] == "HARVESTED"
    payload = _payload(db, "org/ok")
    assert payload["split"] == "train"   # the canonical default, recorded
    assert "config" not in payload
    db.close()


def test_bulk_uses_preview_resolved_split_without_rerunning_fallback(tmp_path, monkeypatch):
    """The BULK open (post-verdict) consumes the preview-resolved split
    directly: its first attempt is split='test' (no 'train' re-attempt,
    no second seam consultation) — the coordinator wiring, not the
    chooser, is what keeps preview and bulk on the same stream shape."""
    _patch_llm(monkeypatch)
    calls: List[Tuple[Optional[str], str]] = []

    def loader(ds_id: str, name: Optional[str] = None, split: str = "train",
               streaming: bool = True) -> Any:
        calls.append((name, split))
        if split == "train":
            raise ValueError(BAD_SPLIT_ERROR)
        return iter([{"content": "bulk row one"}, {"content": "bulk row two"}])

    split_calls: Dict[str, int] = {"n": 0}
    _patch_seams(monkeypatch, splits=["filedata"], split_calls=split_calls)
    db = _db(tmp_path, "bulkreuse")

    res = harvest_category(
        "physics", {"search_query": "q", "modality": "text"},
        _cfg(tmp_path, "bulkreuse"), _EnrichedAPI([_DS("org/bulk", "sha1", "2026-01-01")]), db,
        dataset_loader=loader,
    )

    assert res["datasets_harvested"] == 1
    # preview attempt 1 failed -> preview retry (filedata, via the ONE seam
    # call) -> bulk open (filedata, first try, no new seam call)
    assert calls == [(None, "train"), (None, "filedata"), (None, "filedata")]
    assert split_calls["n"] == 1  # the fallback ran once, for the preview
    assert calls[-1] == (None, "filedata")  # the bulk stream shape
    db.close()


# ==================== (14) EMPTY_DATASET recording surface


def test_empty_dataset_records_split_and_config_choice(tmp_path, monkeypatch):
    """EMPTY_DATASET keeps its version-stable semantics and now records
    the resolved stream choice too: a config-set dataset whose chosen
    (non-holdout) split stream yields nothing records EMPTY_DATASET with
    split='filedata' + config='default' in schema_json. (P0-2: the
    fallback split name is a non-holdout role; the recording surface is
    unchanged.)"""
    _patch_llm(monkeypatch)

    def loader(ds_id: str, name: Optional[str] = None, split: str = "train",
               streaming: bool = True) -> Any:
        if name is None:
            raise ValueError(CONFIG_MISSING_ERROR)
        if split == "train":
            raise ValueError(BAD_SPLIT_ERROR)
        return iter([])  # the stream answers: simply finished

    _patch_seams(monkeypatch, splits=["filedata"], configs=["default"])
    db = _db(tmp_path, "empty5")

    harvest_category(
        "physics", {"search_query": "q", "modality": "text"},
        _cfg(tmp_path, "empty5"), _EnrichedAPI([_DS("org/empty5", "sha1", "2026-01-01")]), db,
        dataset_loader=loader,
    )

    row = db.dataset_row("org/empty5", "physics")
    assert row["status"] == "EMPTY_DATASET"
    payload = _payload(db, "org/empty5")
    assert payload["split"] == "filedata"
    assert payload["config"] == "default"
    db.close()


# ==================== (11) no status / taxonomy change


def test_load_error_status_and_frozen_taxonomy_unchanged(tmp_path, monkeypatch):
    """LIVE-5 adds a schema_json SIGNAL, never a status: the frozen
    11-code taxonomy is byte-identical, LOAD_ERROR keeps its transient-
    backoff family membership, a no-fallback dataset still records
    plain LOAD_ERROR, and a recovered one records plain HARVESTED —
    no 'HARVESTED_FALLBACK' or 12th code anywhere."""
    # Taxonomy pins (the unchanged constants, not re-typed).
    assert len(gh._KNOWN_STATUS_CODES) == 11
    assert gh.TRANSIENT_ERROR_STATUSES == ("GEMMA_ERROR", "LOAD_ERROR")
    assert "LOAD_ERROR" in gh._KNOWN_STATUS_CODES
    assert "HARVESTED" in gh.TERMINAL_STATUSES

    _patch_llm(monkeypatch)

    def loader(ds_id: str, name: Optional[str] = None, split: str = "train",
               streaming: bool = True) -> Any:
        if split == "train":
            raise ValueError(BAD_SPLIT_ERROR)
        return iter([{"content": "recovered row one"}, {"content": "recovered row two"}])

    _patch_seams(monkeypatch, splits=[])  # seam available, but NO fallback exists
    db = _db(tmp_path, "taxonomy")

    # (a) no fallback -> the SAME LOAD_ERROR status code as pre-LIVE-5
    harvest_category(
        "physics", {"search_query": "q", "modality": "text"},
        _cfg(tmp_path, "taxonomy"), _EnrichedAPI([_DS("org/t1", "sha1", "2026-01-01")]), db,
        dataset_loader=loader,
    )
    assert db.dataset_row("org/t1", "physics")["status"] == "LOAD_ERROR"

    # (b) recovered -> the SAME HARVESTED status code (not a new one);
    # a fresh dataset id so the first recording does not interfere.
    # P0-2: the fallback split is a non-holdout role ('filedata').
    monkeypatch.setattr(gh, "hf_get_dataset_split_names", lambda ds_id: ["filedata"])
    res = harvest_category(
        "physics", {"search_query": "q", "modality": "text"},
        _cfg(tmp_path, "taxonomy"), _EnrichedAPI([_DS("org/t2", "sha2", "2026-01-02")]), db,
        dataset_loader=loader,
    )
    assert res["datasets_harvested"] == 1
    assert db.dataset_row("org/t2", "physics")["status"] == "HARVESTED"
    db.close()
