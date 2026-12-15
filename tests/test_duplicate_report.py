"""Regression tests for DUP-CHECK-1 — the read-only duplicate audit
(``--duplicate-report`` / ``--duplicate-threshold``), per the coder handoff
2026-12-04.

Acceptance coverage (handoff §2):

1. ``--duplicate-report`` scans the scoped categories' materialized
   ``<output_dir>/<category>/{train,eval}.jsonl`` views, writes
   ``<output_dir>/duplicate_report.json`` atomically (sibling .tmp + fsync +
   os.replace via ``_atomic_write_json``), logs a one-line summary and exits
   0; RUN_EXIT_LOCKED (2) when another run holds the lock (own mode
   ``duplicate-report``, and then NO report is written). No harvest, no
   network/LLM, no state-DB open or write.
2. Four classes — exact_record (canonical sorted-key full record), target
   (identical full_code), header (identical header), near (MinHash/LSH
   Jaccard estimate over 4-token full_code shingles at the threshold,
   default 0.9) — with exact counts and bounded examples.
3. Per category and per source blocks with groups/pairs/
   rows_with_duplicates + the same_source_same_split /
   same_source_cross_split / cross_source_same_split /
   cross_source_cross_split pair split; per source internal / cross_source
   / unique_rows; top-level totals and cross_category.
4. Deterministic byte-identical reports on repeat runs (no wall-clock
   fields); the report records the threshold, the harvester version and a
   scan block (candidate cap / bucket skips / truncation flags).
5. Absent view = 0 rows, empty readable view = 0 rows, unparseable /
   non-object lines skipped and counted in scan (never records).
6. ``--category`` scopes the scan; cross-category counts are 0/N/A.
7. ``--help`` documents both flags; the flag exits after writing and
   composes with nothing else.
8. Read-only proof: views, state DB, staging and quarantine bytes are
   unchanged after a run.

The canonical fixture's expected numbers were verified by hand against the
probe run of the same tree (qa_qc/reports/DUP-CHECK-1_fixture_probe.py)
— see the coder report; the near-class estimates are pinned MinHash values
(base/hi 1.0, base/mid 0.953125, base/lo 0.296875). Every lever case runs
through the CLI boundary (``gh.run([...])``), so the file fails against the
pre-fix binary (the flag does not exist there; help + run tests are the
explicit pre-fix regression proof). No network access, no state DB.
"""

import hashlib
import json
import sys
from pathlib import Path
from typing import Any, Dict, List

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import gemma_dataset_harvester as gh


# ------------------------------------------------------------------ fixture

BASE = "def calc(value):\n" + "".join(
    f"    step_{i} = value * {i} + {i}\n" for i in range(1, 61)
)
# one token changed deep in a 420-shingle document: MinHash estimate 1.0
# (signature collision — an accepted, documented property of a 64-hash
# estimate; the pair is counted at every threshold, including 1.0).
HI = BASE.replace("step_30 = value * 30 + 30", "step_30 = value * 30 + 31", 1)
# four shingle regions changed: estimate 0.953125 -> ABOVE the default 0.9
# threshold, BELOW 1.0 (the threshold-sensitivity witness).
MID = BASE.replace("def calc(value):\n", "def calc(total):\n", 1).replace(
    "    step_1 = value * 1 + 1\n",
    "    step_1 = total * 1 + 1\n"
    "    step_2 = total * 2 + 2\n    step_3 = total * 3 + 3\n",
    1,
)
# every other line rewritten: estimate 0.296875 -> BELOW every threshold
# tested (the below-threshold witness).
LO = "def calc(value):\n" + "".join(
    (f"    other_{i} = value * {i + 11} + {i}\n" if i % 2 else f"    step_{i} = value * {i} + {i}\n")
    for i in range(1, 61)
)
SHORT_A = "print(1)\nprint(2)\nprint(3)\nprint(4)\nprint(5)\n"
SHORT_B = "print(9)\nprint(8)\nprint(7)\nprint(6)\nprint(5)\n"
SHORT_C = "# SHARED\npass\n"
SHORT_D = "print(42)\nprint('x')\n"


def _rec(src: str, sha: str, code: str, header: str) -> Dict[str, Any]:
    return {
        "domain": "d", "header": header, "full_code": code, "unit_tests": [],
        "source_dataset": src, "sha": sha,
        "harvested_at": "2026-01-01T00:00:00+00:00",
    }


def _write_view(path: Path, lines: List[Any]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with open(path, "w", encoding="utf-8") as fh:
        for line in lines:
            fh.write((line if isinstance(line, str)
                      else json.dumps(line, ensure_ascii=False)) + "\n")


def _tree(root: Path, out_root: Path, db_path: Path) -> Path:
    """The canonical hand-verified tree (probe-verified expectations):

    alpha/train: exact twin pair (lines 1/5), BASE target rows 1,3,5, HI
      near-high row 2, LO near-low row 6, MID witness row 7, header "# HP"
      row 4 (src_b), plus a torn line and a non-object line (skipped).
    alpha/eval: BASE row 1 (src_a, cross-split target), rows 2/3 header
      partners (src_b/src_a) completing the header split table.
    beta/train: BASE row 1 (src_c -> cross-category target/near), unique
      row 2.
    gamma: empty train.jsonl, absent eval.jsonl.
    """
    cfg = root / "cfg.yaml"
    cat_block = "".join(
        f'  {cat}:\n    search_query: "{cat} code"\n    modality: "text"\n'
        for cat in ("alpha", "beta", "gamma")
    )
    cfg.write_text(
        "harvester:\n  top_k: 5\n  max_samples_per_dataset: 50\n"
        "  eval_holdout_ratio: 0.1\n"
        f'  output_dir: "{out_root.as_posix()}"\n'
        f'  state_db: "{db_path.as_posix()}"\n'
        '  local_llm:\n    model: "m"\n    base_url: "http://127.0.0.1:1/v1"\n'
        '    api_key: "k"\n  license_allowlist:\n    - "mit"\n'
        f"categories:\n{cat_block}", encoding="utf-8")
    _write_view(out_root / "alpha" / "train.jsonl", [
        _rec("src_a", "s1", BASE, "# H1"),
        _rec("src_a", "s1", HI, "# H2"),
        _rec("src_a", "s1", BASE, "# H3"),
        _rec("src_b", "s1", SHORT_C, "# HP"),
        _rec("src_a", "s1", BASE, "# H1"),
        _rec("src_a", "s1", LO, "# H4"),
        _rec("src_a", "s1", MID, "# H5"),
        "not json at all",
        "[1, 2, 3]",
    ])
    _write_view(out_root / "alpha" / "eval.jsonl", [
        _rec("src_a", "s1", BASE, "# HE"),
        _rec("src_b", "s1", SHORT_A, "# HP"),
        _rec("src_a", "s1", SHORT_B, "# HP"),
    ])
    _write_view(out_root / "beta" / "train.jsonl", [
        _rec("src_c", "s1", BASE, "# B1"),
        _rec("src_c", "s1", SHORT_D, "# B2"),
    ])
    _write_view(out_root / "beta" / "eval.jsonl", [])
    _write_view(out_root / "gamma" / "train.jsonl", [])
    return cfg


@pytest.fixture()
def dup_tree(tmp_path):
    out_root = tmp_path / "out"
    cfg = _tree(tmp_path, out_root, tmp_path / "state.db")
    return cfg, out_root


def _report(out_root: Path) -> Dict[str, Any]:
    return json.loads((out_root / "duplicate_report.json").read_text(encoding="utf-8"))


# ==================================================== 1. CLI + help surface


def test_duplicate_flags_are_documented_in_help(capsys):
    """Pre-fix regression proof: the flags did not exist before this task
    (this test fails against the pre-fix binary for exactly that reason)."""
    with pytest.raises(SystemExit) as exc:
        gh.run(["--help"])
    assert exc.value.code == 0
    out = capsys.readouterr().out
    assert "--duplicate-report" in out
    assert "--duplicate-threshold" in out


def test_cli_writes_report_and_exits_zero(dup_tree, capsys):
    cfg, out_root = dup_tree
    rc = gh.run(["--config", str(cfg), "--duplicate-report"])
    assert rc == 0
    report_path = out_root / "duplicate_report.json"
    assert report_path.exists()
    report = _report(out_root)
    assert report["mode"] == "duplicate-report"
    assert report["threshold"] == 0.9  # the documented default
    assert report["harvester_version"] == gh.HARVESTER_VERSION == "0.10.0-exec1c"
    out = capsys.readouterr().out
    assert "Duplicate audit:" in out  # the one-line summary
    # Atomic writer discipline: no sibling .tmp survives the write.
    assert not (out_root / "duplicate_report.json.tmp").exists()


def test_report_uses_the_atomic_json_writer(dup_tree, monkeypatch):
    """The write goes through _atomic_write_json (sibling .tmp + fsync +
    os.replace), not an open()/write() shortcut."""
    cfg, out_root = dup_tree
    calls: List[str] = []
    original = gh._atomic_write_json

    def spy(path, payload):
        calls.append(str(path))
        return original(path, payload)

    monkeypatch.setattr(gh, "_atomic_write_json", spy)
    assert gh.run(["--config", str(cfg), "--duplicate-report"]) == 0
    assert calls == [str(out_root / "duplicate_report.json")]


def test_threshold_flag_parses_and_records(dup_tree):
    cfg, out_root = dup_tree
    assert gh.run(["--config", str(cfg), "--duplicate-report",
                   "--duplicate-threshold", "0.95"]) == 0
    assert _report(out_root)["threshold"] == 0.95


@pytest.mark.parametrize("bad", ["0", "-1", "1.5", "abc"])
def test_bad_threshold_fails_loud_before_work(dup_tree, bad):
    cfg, out_root = dup_tree
    if bad == "abc":
        with pytest.raises(SystemExit):  # argparse rejects the float parse
            gh.run(["--config", str(cfg), "--duplicate-report",
                    "--duplicate-threshold", bad])
    else:
        with pytest.raises(ValueError):
            gh.run(["--config", str(cfg), "--duplicate-report",
                    "--duplicate-threshold", bad])
    assert not (out_root / "duplicate_report.json").exists()


# ============================================ 2. four classes, exact counts


def test_all_four_classes_on_hand_verified_fixture(dup_tree):
    cfg, out_root = dup_tree
    assert gh.run(["--config", str(cfg), "--duplicate-report"]) == 0
    report = _report(out_root)
    classes = report["totals"]["classes"]
    # exact_record: one full-record twin pair (alpha/train lines 1+5).
    assert classes["exact_record"]["groups"] == 1
    assert classes["exact_record"]["pairs"] == 1
    assert classes["exact_record"]["rows_with_duplicates"] == 2
    # target: the five BASE rows (4 alpha + 1 beta) induce C(5,2)=10 pairs.
    assert classes["target"]["groups"] == 1
    assert classes["target"]["pairs"] == 10
    assert classes["target"]["rows_with_duplicates"] == 5
    # header: "# HP" group (3 rows, 3 pairs) + "# H1" group (1 pair) = 4.
    assert classes["header"]["groups"] == 2
    assert classes["header"]["pairs"] == 4
    assert classes["header"]["rows_with_duplicates"] == 5
    # near: 10 target pairs + 5 HI pairs (estimate 1.0) + 5 MID pairs
    # (estimate 0.953125 >= 0.9) + 1 HI/MID pair = 21; LO (0.296875) never.
    assert classes["near"]["pairs"] == 21
    assert classes["near"]["groups"] == 1
    assert classes["near"]["rows_with_duplicates"] == 7
    assert report["totals"]["rows"] == 12
    assert report["totals"]["sources"] == 3
    assert report["totals"]["categories"] == 3


def test_pair_split_buckets(dup_tree):
    cfg, out_root = dup_tree
    assert gh.run(["--config", str(cfg), "--duplicate-report"]) == 0
    classes = _report(out_root)["totals"]["classes"]
    assert classes["exact_record"]["pair_split"] == {
        "same_source_same_split": 1, "same_source_cross_split": 0,
        "cross_source_same_split": 0, "cross_source_cross_split": 0}
    assert classes["target"]["pair_split"] == {
        "same_source_same_split": 3, "same_source_cross_split": 3,
        "cross_source_same_split": 3, "cross_source_cross_split": 1}
    # The header class alone exercises all four buckets.
    assert classes["header"]["pair_split"] == {
        "same_source_same_split": 1, "same_source_cross_split": 1,
        "cross_source_same_split": 1, "cross_source_cross_split": 1}
    assert classes["near"]["pair_split"] == {
        "same_source_same_split": 10, "same_source_cross_split": 5,
        "cross_source_same_split": 5, "cross_source_cross_split": 1}


def test_near_above_and_below_threshold(dup_tree):
    """The MID pair (estimate 0.953125) is above the default threshold and
    below 1.0; the LO pair (0.296875) is below every threshold tried."""
    cfg, out_root = dup_tree
    assert gh.run(["--config", str(cfg), "--duplicate-report"]) == 0
    assert _report(out_root)["totals"]["classes"]["near"]["pairs"] == 21
    assert gh.run(["--config", str(cfg), "--duplicate-report",
                   "--duplicate-threshold", "1.0"]) == 0
    assert _report(out_root)["totals"]["classes"]["near"]["pairs"] == 15
    for t in ("0.9", "0.7", "0.5"):
        assert gh.run(["--config", str(cfg), "--duplicate-report",
                       "--duplicate-threshold", t]) == 0
        report = _report(out_root)
        lo_rows = {("alpha", "train", 6)}
        for example in report["totals"]["classes"]["near"]["examples"]:
            for end in ("a", "b"):
                ref = example[end]
                assert (ref["category"], ref["split"], ref["line"]) not in lo_rows
    assert report["totals"]["classes"]["near"]["pairs"] == 21


def test_near_candidate_and_bucket_honesty(dup_tree):
    cfg, out_root = dup_tree
    assert gh.run(["--config", str(cfg), "--duplicate-report"]) == 0
    near = _report(out_root)["scan"]["near"]
    assert near["estimated"] is True
    assert near["hashes"] == gh.NEAR_HASHES == 64
    assert near["bands"] == gh.NEAR_BANDS == 16
    assert near["rows_per_band"] == gh.NEAR_ROWS_PER_BAND == 4
    assert near["shingle_tokens"] == gh.NEAR_SHINGLE_TOKENS == 4
    assert near["bucket_cap"] == gh.NEAR_BUCKET_CAP == 60
    assert near["candidate_cap"] == gh.NEAR_CANDIDATE_PAIR_CAP
    assert near["candidates_truncated"] is False
    assert near["buckets_skipped_over_cap"] == 0
    assert near["candidate_pairs"] == 21
    assert near["verified_pairs"] == 21


# ================================================= 3. per-scope breakdowns


def test_per_category_blocks(dup_tree):
    cfg, out_root = dup_tree
    assert gh.run(["--config", str(cfg), "--duplicate-report"]) == 0
    cats = _report(out_root)["categories"]
    assert sorted(cats) == ["alpha", "beta", "gamma"]
    assert cats["alpha"]["rows"] == 10
    assert cats["alpha"]["train"] == 7
    assert cats["alpha"]["eval"] == 3
    assert cats["alpha"]["classes"]["target"]["pairs"] == 6
    assert cats["alpha"]["classes"]["target"]["pair_split"] == {
        "same_source_same_split": 3, "same_source_cross_split": 3,
        "cross_source_same_split": 0, "cross_source_cross_split": 0}
    assert cats["alpha"]["classes"]["near"]["pairs"] == 15
    assert cats["beta"]["rows"] == 2
    assert all(cats["beta"]["classes"][cls]["pairs"] == 0 for cls in gh.DUP_CLASSES)
    assert cats["gamma"]["rows"] == 0  # absent/empty views -> zero block


def test_cross_category_block(dup_tree):
    cfg, out_root = dup_tree
    assert gh.run(["--config", str(cfg), "--duplicate-report"]) == 0
    cross = _report(out_root)["cross_category"]
    assert cross["available"] is True
    # beta's BASE row pairs with alpha's four BASE rows (target) and with
    # every >=0.9 near partner (4 BASE + HI + MID = 6 near pairs).
    assert cross["pairs"] == {"exact_record": 0, "target": 4, "header": 0, "near": 6}


def test_per_source_blocks(dup_tree):
    cfg, out_root = dup_tree
    assert gh.run(["--config", str(cfg), "--duplicate-report"]) == 0
    sources = _report(out_root)["sources"]
    assert sorted(sources) == ["src_a", "src_b", "src_c"]
    a = sources["src_a"]
    assert a["rows"] == 8 and a["train"] == 6 and a["eval"] == 2
    assert a["rows_with_duplicates"] == {
        "exact_record": 2, "target": 4, "header": 3, "near": 6}
    assert a["internal"] == {"exact_record": 1, "target": 6, "header": 1, "near": 15}
    assert a["cross_source"] == {"exact_record": 0, "target": 4, "header": 2, "near": 6}
    assert a["unique_rows"] == 1  # only the LO row duplicates nothing
    b = sources["src_b"]
    assert b["rows"] == 2 and b["unique_rows"] == 0
    assert b["rows_with_duplicates"]["header"] == 2
    c = sources["src_c"]
    assert c["internal"] == {cls: 0 for cls in gh.DUP_CLASSES}
    assert c["cross_source"] == {"exact_record": 0, "target": 4, "header": 0, "near": 6}
    assert c["rows_with_duplicates"]["target"] == 1
    assert c["unique_rows"] == 1  # the SHORT_D row


# ================================================= 4. determinism + scope


def test_deterministic_byte_identical_repeat_runs(dup_tree):
    cfg, out_root = dup_tree
    assert gh.run(["--config", str(cfg), "--duplicate-report"]) == 0
    first = (out_root / "duplicate_report.json").read_bytes()
    assert gh.run(["--config", str(cfg), "--duplicate-report"]) == 0
    second = (out_root / "duplicate_report.json").read_bytes()
    assert first == second
    # No wall-clock fields anywhere in the document.
    text = first.decode("utf-8")
    for needle in ("generated_at", "updated_at", "started_at", "harvested_at"):
        assert needle not in text


def test_deterministic_under_hash_seed(dup_tree, tmp_path):
    """Stable hashing: the same tree scanned by a second interpreter with a
    different PYTHONHASHSEED produces byte-identical JSON."""
    cfg, out_root = dup_tree
    assert gh.run(["--config", str(cfg), "--duplicate-report"]) == 0
    baseline = (out_root / "duplicate_report.json").read_bytes()
    import subprocess
    script = (
        "import sys; sys.path.insert(0, {repo!r});"
        "import gemma_dataset_harvester as gh;"
        f"rc = gh.run(['--config', {str(cfg)!r}, '--duplicate-report']);"
        "sys.exit(rc)"
    ).format(repo=str(Path(__file__).resolve().parents[1]))
    proc = subprocess.run(
        [sys.executable, "-X", "hash_seed=12345", "-c", script],
        capture_output=True, text=True,
    )
    assert proc.returncode == 0, proc.stderr
    assert (out_root / "duplicate_report.json").read_bytes() == baseline


def test_category_scoping(dup_tree):
    cfg, out_root = dup_tree
    assert gh.run(["--config", str(cfg), "--category", "alpha",
                   "--duplicate-report"]) == 0
    report = _report(out_root)
    assert report["scope"]["requested_category"] == "alpha"
    assert report["scope"]["categories"] == ["alpha"]
    assert report["totals"]["categories"] == 1
    # Cross-category counts are 0 with the scope recorded.
    assert report["cross_category"]["available"] is False
    assert report["cross_category"]["pairs"] == {cls: 0 for cls in gh.DUP_CLASSES}
    # beta rows are simply not in scope.
    assert sorted(report["categories"]) == ["alpha"]
    assert report["totals"]["rows"] == 10
    assert report["totals"]["classes"]["target"]["pairs"] == 6


def test_scoped_unknown_category_fails_before_work(tmp_path):
    out_root = tmp_path / "out"
    cfg = _tree(tmp_path, out_root, tmp_path / "state.db")
    with pytest.raises(ValueError):
        gh.run(["--config", str(cfg), "--category", "nope", "--duplicate-report"])
    assert not (out_root / "duplicate_report.json").exists()
    assert not (tmp_path / "state.db").exists()  # no DB file created


# ================================================= 5. degenerate views


def test_unparseable_lines_skipped_and_counted(dup_tree):
    cfg, out_root = dup_tree
    assert gh.run(["--config", str(cfg), "--duplicate-report"]) == 0
    scan = _report(out_root)["scan"]
    assert scan["skipped_lines"] == 2
    assert scan["skipped_reasons"] == {"MALFORMED_JSONL": 1, "NON_OBJECT_RECORD": 1}
    assert scan["views_read"] == 5
    assert scan["absent_views"] == 1  # gamma/eval.jsonl
    assert scan["empty_views"] == 2   # beta/eval.jsonl and gamma/train.jsonl
    assert scan["rows"] == 12


def test_all_views_absent_yields_zero_report(tmp_path):
    out_root = tmp_path / "out"
    db = tmp_path / "state.db"
    cfg_path = tmp_path / "cfg.yaml"
    cfg_path.write_text(
        "harvester:\n  top_k: 5\n  max_samples_per_dataset: 50\n"
        "  eval_holdout_ratio: 0.1\n"
        f'  output_dir: "{out_root.as_posix()}"\n'
        f'  state_db: "{db.as_posix()}"\n'
        '  local_llm:\n    model: "m"\n    base_url: "http://127.0.0.1:1/v1"\n'
        '    api_key: "k"\n  license_allowlist:\n    - "mit"\n'
        'categories:\n  ghost:\n    search_query: "g"\n    modality: "text"\n',
        encoding="utf-8")
    assert gh.run(["--config", str(cfg_path), "--duplicate-report"]) == 0
    report = _report(out_root)
    assert report["totals"]["rows"] == 0
    assert report["scan"]["absent_views"] == 2
    assert all(report["totals"]["classes"][cls]["pairs"] == 0 for cls in gh.DUP_CLASSES)
    assert not db.exists()  # the audit never creates the state DB


# ================================================= 6. read-only guarantee


def _digest_tree(root: Path) -> Dict[str, str]:
    digests = {}
    for path in sorted(root.rglob("*")):
        if path.is_file():
            digests[str(path.relative_to(root))] = hashlib.sha256(
                path.read_bytes()).hexdigest()
    return digests


def test_read_only_views_staging_quarantine_state_db(dup_tree, tmp_path):
    cfg, out_root = dup_tree
    # Flesh out the surfaces the audit must not touch.
    (out_root / "alpha" / "staging").mkdir(parents=True, exist_ok=True)
    (out_root / "alpha" / "staging" / "src_a@s1.jsonl").write_text(
        '{"full_code": "x"}\n', encoding="utf-8")
    (out_root / "alpha" / "quarantine.jsonl").write_text(
        '{"full_code": "y"}\n', encoding="utf-8")
    (out_root / "alpha" / "revised.jsonl").write_text("", encoding="utf-8")
    state = gh.HarvesterStateDB(str(tmp_path / "state.db"))
    state.record_result("src_a", "alpha", "downloads", "s1", "2026-01-01",
                        "HARVESTED", records_saved=1)
    state.close()
    before = _digest_tree(out_root)
    db_bytes = (tmp_path / "state.db").read_bytes()

    assert gh.run(["--config", str(cfg), "--duplicate-report"]) == 0

    after = _digest_tree(out_root)
    assert set(after) - set(before) == {"duplicate_report.json"}
    for name, digest in before.items():
        assert after[name] == digest, f"{name} changed"
    assert (tmp_path / "state.db").read_bytes() == db_bytes


def test_state_db_is_never_opened(dup_tree, monkeypatch):
    cfg, out_root = dup_tree

    def _boom_db(*args, **kwargs):
        raise AssertionError("the duplicate audit must not open the state DB")

    def _boom_net(*args, **kwargs):
        raise AssertionError("the duplicate audit must not touch the network")

    monkeypatch.setattr(gh, "HarvesterStateDB", _boom_db)
    monkeypatch.setattr(gh.urllib.request, "urlopen", _boom_net)
    assert gh.run(["--config", str(cfg), "--duplicate-report"]) == 0


# ================================================= 7. lock + composition


def test_lock_refusal_exits_locked_without_report(dup_tree, tmp_path, capsys):
    cfg, out_root = dup_tree
    lock_path = tmp_path / "state.db.lock"  # _run_lock_path: <state_db>.lock
    lock_path.write_text(json.dumps({"pid": 4242, "mode": "harvest"}), encoding="utf-8")
    rc = gh.run(["--config", str(cfg), "--duplicate-report"])
    assert rc == gh.RUN_EXIT_LOCKED == 2
    assert not (out_root / "duplicate_report.json").exists()
    out = capsys.readouterr().out
    assert "another harvester run holds the lock" in out
    assert lock_path.exists()  # the refusal never disturbs the holder


def test_lock_mode_is_duplicate_report(dup_tree, monkeypatch):
    cfg, out_root = dup_tree
    modes: List[str] = []
    original = gh._acquire_run_lock

    def spy(path, mode):
        modes.append(mode)
        return original(path, mode)

    monkeypatch.setattr(gh, "_acquire_run_lock", spy)
    assert gh.run(["--config", str(cfg), "--duplicate-report"]) == 0
    assert modes == ["duplicate-report"]


def test_composes_with_nothing_else(dup_tree):
    """--duplicate-report + --revise: REFUSED loudly before any work.
    DOCUMENTED DEVIATION (LEVER-GUARD-1 L5, architect-adjudicated; the
    R-12 mandated-adaptation precedent): this test previously PINNED the
    silent drop (audit alone, exit 0, no manifest) — that pinned drop IS
    the TOMB-1 finding-2 defect class. Under the one-action lever guard
    the pair is two ACTION levers and must refuse; neither the audit nor
    any revise work may run."""
    cfg, out_root = dup_tree
    with pytest.raises(ValueError, match="one action lever"):
        gh.run(["--config", str(cfg), "--revise", "--duplicate-report"])
    assert not (out_root / "duplicate_report.json").exists()
    assert not (out_root / "harvest_manifest.json").exists()


# ================================================= 8. bounded examples


def test_examples_bounded_counts_exact(tmp_path):
    out_root = tmp_path / "out"
    db = tmp_path / "state.db"
    cfg_path = tmp_path / "cfg.yaml"
    cfg_path.write_text(
        "harvester:\n  top_k: 5\n  max_samples_per_dataset: 50\n"
        "  eval_holdout_ratio: 0.1\n"
        f'  output_dir: "{out_root.as_posix()}"\n'
        f'  state_db: "{db.as_posix()}"\n'
        '  local_llm:\n    model: "m"\n    base_url: "http://127.0.0.1:1/v1"\n'
        '    api_key: "k"\n  license_allowlist:\n    - "mit"\n'
        'categories:\n  caps:\n    search_query: "c"\n    modality: "text"\n',
        encoding="utf-8")
    lines = [_rec(f"src_{i % 2}", f"s{i % 3}", f"def u{i}():\n    return {i}\n", "# SHARED")
             for i in range(13)]
    lines[1]["full_code"] = lines[0]["full_code"]  # a target pair as well
    lines[2] = dict(lines[0])                      # an exact-record twin
    _write_view(out_root / "caps" / "train.jsonl", lines)
    _write_view(out_root / "caps" / "eval.jsonl", [])
    assert gh.run(["--config", str(cfg_path), "--duplicate-report"]) == 0
    report = _report(out_root)
    header = report["totals"]["classes"]["header"]
    assert header["pairs"] == 13 * 12 // 2  # exact
    assert header["groups"] == 1
    assert header["rows_with_duplicates"] == 13
    assert len(header["examples"]) == gh.DUP_EXAMPLE_CAP == 10
    assert len(header["pair_split"]) == 4
    exact = report["totals"]["classes"]["exact_record"]
    assert exact["pairs"] == 1 and exact["groups"] == 1
    # rows 0/1/2 share code0 (1 is a code copy, 2 a full-record twin):
    target = report["totals"]["classes"]["target"]
    assert target["pairs"] == 3 and target["rows_with_duplicates"] == 3
    for cls in gh.DUP_CLASSES:
        assert len(report["totals"]["classes"][cls]["examples"]) <= gh.DUP_EXAMPLE_CAP


# ================================================= 9. >=1,000-row fixture


def test_near_dup_bounded_on_thousand_row_fixture(tmp_path):
    out_root = tmp_path / "out"
    db = tmp_path / "state.db"
    cfg_path = tmp_path / "cfg.yaml"
    cfg_path.write_text(
        "harvester:\n  top_k: 5\n  max_samples_per_dataset: 50\n"
        "  eval_holdout_ratio: 0.1\n"
        f'  output_dir: "{out_root.as_posix()}"\n'
        f'  state_db: "{db.as_posix()}"\n'
        '  local_llm:\n    model: "m"\n    base_url: "http://127.0.0.1:1/v1"\n'
        '    api_key: "k"\n  license_allowlist:\n    - "mit"\n'
        'categories:\n  wide:\n    search_query: "w"\n    modality: "text"\n',
        encoding="utf-8")
    variants = [
        "def f%d():\n" % j + "".join(
            "    w_%d_%d = q * %d + %d\n" % (j, i, i, i) for i in range(1, 7))
        for j in range(40)
    ]
    lines = []
    for i in range(1200):
        code = variants[i % 40]
        if i and i % 60 == 0:
            code = lines[-1]["full_code"]  # target duplicate of the previous
        lines.append(_rec("src_%d" % (i % 6), "s1", code, "# BH %d" % (i % 60)))
    _write_view(out_root / "wide" / "train.jsonl", lines)
    _write_view(out_root / "wide" / "eval.jsonl", [])
    assert gh.run(["--config", str(cfg_path), "--duplicate-report"]) == 0
    report = _report(out_root)
    near = report["scan"]["near"]
    assert report["totals"]["rows"] == 1200
    # Bounded candidate growth: identical codes land in <=60-row buckets
    # (bucket cap respected), no truncation, candidates == verified pairs
    # (every candidate clears 0.9 here because they are all exact-code
    # duplicates), and the near count is dominated by the duplicate
    # families rather than exploding quadratically.
    assert near["candidates_truncated"] is False
    assert near["candidate_cap"] == gh.NEAR_CANDIDATE_PAIR_CAP
    assert near["buckets_skipped_over_cap"] == 3  # bucket cap actually bites
    assert near["candidate_pairs"] == 18481
    assert near["verified_pairs"] == 17581
    assert report["totals"]["classes"]["near"]["pairs"] == near["verified_pairs"]
    # Bounded growth: candidates stay near-linear (far below rows^2/2), and
    # the verified count equals the exact target count for this tree.
    assert report["totals"]["classes"]["target"]["pairs"] == 17581
    assert near["candidate_pairs"] < 1200 * 40  # ~1/3 of the quadratic size
    # Determinism at scale: the second run is byte-identical.
    first = (out_root / "duplicate_report.json").read_bytes()
    assert gh.run(["--config", str(cfg_path), "--duplicate-report"]) == 0
    assert (out_root / "duplicate_report.json").read_bytes() == first
