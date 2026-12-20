"""Regression tests for DBF-G4-RELEASE-GATE (whole-view release gate +
subset builder; design record handoffs/DBF-G4-RELEASE-GATE_design.md,
coder handoff criteria E1-E8, agreement row G4 of
CA_DATABASE_FINALIZATION_HANDOFF.md).

Coverage map:
- E2  strict release-spec validation matrix for BOTH levers (unknown/
      missing/wrong-type keys, duplicate contributors, public destination
      scope, rows 0/bool/float, expected-hash shape, report_path inside
      the package, source_config build-vs-gate asymmetry) — every
      refusal a bounded single-line ValueError with NOTHING created.
- E3  build happy path (frozen package layout, approved-only view rows,
      byte-exact staging/provenance, consistent state-DB backup with
      integrity ok, redacted release_config, exact manifest), custom
      report path, temp cleanup, source-untouched, build refusals
      (non-empty package_dir, bad/missing source config, missing source
      DB, malformed source view, source lock held -> exit 2).
- E4  gate blocked matrix (exit 3 + receipt status blocked + the
      expected machine issue code for every defect class) and the
      precondition ValueErrors (missing/invalid package, config,
      manifest) that write NOTHING.
- E4  read-only guarantee: package byte-identical before/after the
      gate; no lock/report inside the package.
- E5  receipt field order/shape pins.
- E7  six copy-based falsification mutants (a)-(f) with unique module
      anchors + a pristine control: throwaway tmp copies of the module
      + this test file, each mutant killed by its intended test (an
      import smoke proves the kill is behavioral, not a SyntaxError).
- E1  --help documents both levers; lever-guard integration lives in
      tests/test_lever_guard.py (additive cases there).

All fixtures are synthetic offline candidates crafted under tmp_path
(state DB with harvested rows + valid content_index split ownership +
provenance.v2 sidecars + ALLOWED license resolution; helper shapes
modeled on tests/test_remediation_p0p1_iter5.py). No network, no LLM.
"""

import json
import os
import shutil
import sqlite3
import subprocess
import sys
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

import pytest
import yaml

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import gemma_dataset_harvester as gh

DEFAULT_CAT = "pycode"
VIEW_NAMES = ("train.jsonl", "eval.jsonl")


# ------------------------------------------------------------- helpers


def _atomic_write(path: Path, text: str) -> None:
    tmp = Path(str(path) + ".tmp")
    tmp.write_text(text, encoding="utf-8", newline="\n")
    os.replace(tmp, path)


def _assert_bounded(excinfo: Any) -> str:
    msg = str(excinfo.value)
    assert "\n" not in msg and "\r" not in msg
    assert len(msg) < 500
    return msg


def _receipt(report_path: Path) -> Dict[str, Any]:
    return json.loads(Path(report_path).read_text(encoding="utf-8"))


def _tree_hashes(root: Path) -> Dict[str, Optional[str]]:
    snap: Dict[str, Optional[str]] = {}
    for f in sorted(Path(root).rglob("*")):
        rel = f.relative_to(root).as_posix()
        if f.is_file():
            snap[rel] = gh._file_sha256(f)
        else:
            snap[rel + "/"] = None
    return snap


def _view_rows(pkg_out: Path, cat: str, view: str) -> List[Dict[str, Any]]:
    text = (pkg_out / cat / view).read_text(encoding="utf-8")
    return [json.loads(line) for line in text.splitlines() if line.strip()]


# ------------------------------------------------- synthetic source fixture


def _rec(ds_id: str, sha: str, tag: str, code: Optional[str] = None) -> Dict[str, Any]:
    return {
        "full_code": code if code is not None else f"def fn_{tag}():\n    return {tag!r}\n",
        "source_dataset": ds_id,
        "sha": sha,
        "header": f"# {tag}",
    }


def _sidecar(ds_id: str, sha: str, staged_count: int, staging_path: Path) -> Dict[str, Any]:
    """A provenance.v2 sidecar that passes _validate_staging_provenance
    for a HARVESTED state row recorded with schema_map={"split": "train"}."""
    return {
        "schema": gh.PROVENANCE_SCHEMA_VERSION,
        "dataset_id": ds_id,
        "revision": sha,
        "split": "train",
        "split_role": "train",
        "config": None,
        "source_row_locator": gh._SOURCE_ROW_LOCATOR,
        "rows_scanned": staged_count,
        "records_staged": staged_count,
        "quarantined_staged": 0,
        "scan_truncated": False,
        "transform_version": gh.HARVESTER_VERSION,
        "revision_pinned_preview": True,
        "revision_pinned_bulk": True,
        "staging_sha256": gh._file_sha256(staging_path),
        "written_at": "2026-12-19T00:00:00+00:00",
    }


def _write_source_config(path: Path, out_root: Path, db_path: Path, cats: List[str]) -> None:
    lines = [
        "harvester:",
        "  top_k: 5",
        "  max_samples_per_dataset: 50",
        "  eval_holdout_ratio: 0.1",
        f'  output_dir: "{out_root.as_posix()}"',
        f'  state_db: "{db_path.as_posix()}"',
        "  local_llm:",
        '    model: "m"',
        '    base_url: "http://127.0.0.1:1/v1"',
        '    api_key: "k"',
        "  license_allowlist:",
        '    - "mit"',
        "categories:",
    ]
    for cat in cats:
        lines += [f"  {cat}:", f'    search_query: "{cat} code"', '    modality: "text"']
    _atomic_write(path, "\n".join(lines) + "\n")


def _craft_source(
    root: Path,
    *,
    second_cat: bool = False,
    beta_license: str = "mit",
    leak: bool = False,
    unclaimed: bool = False,
    flip_ownership: bool = False,
) -> Dict[str, Any]:
    """Hand-craft a fully consistent source candidate (the shapes a
    completed pinned harvest produces): staging + provenance sidecars +
    materialized views + HARVESTED state rows (ALLOWED via the mit
    allowlist) + content_index split ownership. Variants plant the exact
    single defect a blocked-matrix case needs."""
    root = Path(root)
    root.mkdir(parents=True, exist_ok=True)
    out = root / "out"
    db_path = root / "state.db"
    cfg_path = root / "categories.yaml"
    cats = [DEFAULT_CAT] + (["mathcode"] if second_cat else [])
    _write_source_config(cfg_path, out, db_path, cats)

    shared_code = "def answer():\n    return 42\n"
    per_cat: Dict[str, List[Tuple[str, str, str, List, List]]] = {
        DEFAULT_CAT: [
            (
                "org/alpha", "rev-alpha", "mit",
                [("a1", _rec("org/alpha", "rev-alpha", "a1")),
                 ("a2", _rec("org/alpha", "rev-alpha", "a2"))]
                + ([("a4", _rec("org/alpha", "rev-alpha", "a4", code=shared_code))]
                   if leak else []),
                [("a3", _rec("org/alpha", "rev-alpha", "a3", code=shared_code))],
            ),
            (
                "org/beta", "rev-beta", beta_license,
                [("b1", _rec("org/beta", "rev-beta", "b1"))],
                [("b2", _rec("org/beta", "rev-beta", "b2"))],
            ),
        ]
    }
    if second_cat:
        per_cat["mathcode"] = [
            (
                "org/gamma", "rev-gamma", "mit",
                [("g1", _rec("org/gamma", "rev-gamma", "g1"))],
                [("g2", _rec("org/gamma", "rev-gamma", "g2"))],
            )
        ]
    skip_claims = {"b1"} if unclaimed else set()
    flip_claims = {"b2"} if flip_ownership else set()

    db = gh.HarvesterStateDB(str(db_path))
    try:
        for cat, entries in per_cat.items():
            cat_dir = out / cat
            cat_dir.mkdir(parents=True, exist_ok=True)
            (cat_dir / "staging").mkdir(parents=True, exist_ok=True)
            train_rows: List[Dict[str, Any]] = []
            eval_rows: List[Dict[str, Any]] = []
            for ds_id, sha, license_value, train_tagged, eval_tagged in entries:
                staged = [rec for _tag, rec in train_tagged + eval_tagged]
                staging_path = gh._corpus_staging_path(cat_dir, ds_id, sha)
                gh._atomic_write_jsonl(staging_path, staged)
                gh._atomic_write_json(
                    gh._provenance_path(cat_dir, ds_id, sha),
                    _sidecar(ds_id, sha, len(staged), staging_path),
                )
                db.record_result(
                    ds_id, cat, "downloads", sha, "2026-01-01", "HARVESTED",
                    records_saved=len(staged),
                    schema_map={"split": "train"},
                    license=license_value,
                )
                train_rows += [rec for _tag, rec in train_tagged]
                eval_rows += [rec for _tag, rec in eval_tagged]
            gh._atomic_write_jsonl(cat_dir / "train.jsonl", train_rows)
            gh._atomic_write_jsonl(cat_dir / "eval.jsonl", eval_rows)
            for split, tagged in (("train", [t for e in entries for t in e[3]]),
                                  ("eval", [t for e in entries for t in e[4]])):
                for tag, rec in tagged:
                    if tag in skip_claims:
                        continue
                    claimed_split = split
                    if tag in flip_claims:
                        claimed_split = "train" if split == "eval" else "eval"
                    db.claim_content(
                        gh._record_content_sha(rec), claimed_split,
                        rec["source_dataset"], cat,
                    )
    finally:
        db.close()

    contributors = []
    for cat, entries in per_cat.items():
        for ds_id, sha, license_value, train_tagged, eval_tagged in entries:
            contributors.append({
                "dataset_id": ds_id, "category": cat, "revision": sha,
                "rows": len(train_tagged) + len(eval_tagged),
                "license": license_value,
            })
    return {
        "root": root, "cfg": cfg_path, "out": out, "db": db_path,
        "cats": cats, "contributors": contributors,
    }


def _write_spec(
    path: Path,
    package_dir: Path,
    contributors: List[Dict[str, Any]],
    cats: List[str],
    *,
    source_config: Optional[Path] = None,
    drop: Tuple[str, ...] = (),
    **overrides: Any,
) -> Path:
    spec: Dict[str, Any] = {
        "schema_version": 1,
        "destination_scope": "private-internal",
        "categories": list(cats),
        "approved_contributors": [
            {"dataset_id": c["dataset_id"], "category": c["category"],
             "revision": c["revision"], "rows": c["rows"]}
            for c in contributors
        ],
        "package_dir": str(package_dir),
    }
    if source_config is not None:
        spec["source_config"] = str(source_config)
    spec.update(overrides)
    for key in drop:
        spec.pop(key, None)
    _atomic_write(Path(path), json.dumps(spec, indent=2) + "\n")
    return Path(path)


def _build_valid_package(tmp_path: Path, *, second_cat: bool = False) -> Dict[str, Any]:
    """Craft the source candidate and run --release-build over it with
    every contributor approved; the build's own gate must pass (exit 0)."""
    src = _craft_source(tmp_path / "cand", second_cat=second_cat)
    pkg = tmp_path / "pkg"
    spec = _write_spec(
        tmp_path / "spec.json", pkg, src["contributors"], src["cats"],
        source_config=src["cfg"],
    )
    rc = gh.run(["--release-build", str(spec)])
    assert rc == 0
    return {
        "src": src, "pkg": pkg, "cats": src["cats"], "spec": spec,
        "report": Path(str(pkg) + ".release_gate_report.json"),
        "contributors": src["contributors"],
    }


def _gate_spec(tmp_path: Path, pkg: Path, contributors: List[Dict[str, Any]],
               cats: List[str], **overrides: Any) -> Path:
    return _write_spec(
        tmp_path / "gate_spec.json", pkg, contributors, cats, **overrides
    )


def _rebuild_manifest(pkg: Path, cats: List[str]) -> None:
    """Recompute the manifest's views/contributors/files blocks from the
    ACTUAL package bytes (for blocked-matrix cases whose tamper must
    leave the manifest internally consistent, isolating one check)."""
    manifest_path = pkg / "release_package_manifest.json"
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    out = pkg / "harvested_datasets"
    views: Dict[str, Dict[str, Any]] = {}
    rows_by_key: Dict[Tuple[str, str, str], Dict[str, Any]] = {}
    for cat in cats:
        views[cat] = {}
        for view in VIEW_NAMES:
            p = out / cat / view
            rows = 0
            if p.exists():
                for line in p.read_text(encoding="utf-8").splitlines():
                    if not line.strip():
                        continue
                    try:
                        rec = json.loads(line)
                    except json.JSONDecodeError:
                        continue
                    if not isinstance(rec, dict):
                        continue
                    rows += 1
                    key = (cat, str(rec.get("source_dataset")), str(rec.get("sha")).strip())
                    info = rows_by_key.setdefault(key, {"rows": 0, "views": []})
                    info["rows"] += 1
                    if view not in info["views"]:
                        info["views"].append(view)
            views[cat][view] = {
                "exists": p.exists(),
                "rows": rows,
                "sha256": gh._file_sha256(p) if p.exists() else None,
                "bytes": p.stat().st_size if p.exists() else 0,
            }
    files = []
    for f in sorted(pkg.rglob("*")):
        if f.is_file() and f.name != "release_package_manifest.json":
            files.append({
                "path": f.relative_to(pkg).as_posix(),
                "sha256": gh._file_sha256(f),
                "bytes": f.stat().st_size,
            })
    manifest["views"] = views
    manifest["contributors"] = [
        {"dataset_id": ds, "category": cat, "revision": sha,
         "rows": info["rows"], "views": sorted(info["views"])}
        for (cat, ds, sha), info in sorted(rows_by_key.items())
    ]
    manifest["files"] = files
    _atomic_write(manifest_path, json.dumps(manifest, indent=2) + "\n")


# ================================================ E2: spec validation matrix


def _buildable_spec(tmp_path: Path, *, for_build: bool = True,
                    **overrides: Any) -> Dict[str, Any]:
    """A spec that is valid EXCEPT for the overridden field under test."""
    base: Dict[str, Any] = {
        "schema_version": 1,
        "destination_scope": "private-internal",
        "categories": [DEFAULT_CAT],
        "approved_contributors": [
            {"dataset_id": "org/alpha", "category": DEFAULT_CAT,
             "revision": "rev-alpha", "rows": 3},
        ],
        "package_dir": str(tmp_path / "pkg"),
    }
    if for_build:
        base["source_config"] = str(tmp_path / "categories.yaml")
    base.update(overrides)
    return base


def _spec_fault(tmp_path: Path, lever: str, spec: Dict[str, Any]) -> str:
    """Write the raw spec, run the lever, require a bounded single-line
    ValueError with NOTHING created (no package, no receipt, no temp)."""
    spec_path = tmp_path / "s.json"
    _atomic_write(spec_path, json.dumps(spec, indent=2) + "\n")
    pkg = Path(spec["package_dir"])
    with pytest.raises(ValueError) as excinfo:
        gh.run([lever, str(spec_path)])
    msg = _assert_bounded(excinfo)
    assert not pkg.exists()
    assert not Path(str(pkg) + ".release_gate_report.json").exists()
    assert list(tmp_path.glob(".release-build-*")) == []
    return msg


@pytest.mark.parametrize("lever", ["--release-build", "--release-gate"])
class TestSpecValidation:
    def test_spec_not_found(self, tmp_path, lever):
        with pytest.raises(ValueError) as excinfo:
            gh.run([lever, str(tmp_path / "no_such_spec.json")])
        assert "release spec not found" in _assert_bounded(excinfo)

    def test_spec_invalid_json(self, tmp_path, lever):
        p = tmp_path / "s.json"
        p.write_text("{not json", encoding="utf-8")
        with pytest.raises(ValueError) as excinfo:
            gh.run([lever, str(p)])
        assert "invalid JSON" in _assert_bounded(excinfo)

    def test_spec_not_object(self, tmp_path, lever):
        p = tmp_path / "s.json"
        p.write_text(json.dumps([1, 2]), encoding="utf-8")
        with pytest.raises(ValueError) as excinfo:
            gh.run([lever, str(p)])
        assert "JSON object" in _assert_bounded(excinfo)

    def test_spec_unknown_key(self, tmp_path, lever):
        spec = _buildable_spec(
            tmp_path, for_build=(lever == "--release-build"), unexpected_key="x"
        )
        msg = _spec_fault(tmp_path, lever, spec)
        assert "unknown key" in msg and "spec.unexpected_key" in msg

    def test_spec_missing_required_key(self, tmp_path, lever):
        spec = _buildable_spec(tmp_path, for_build=(lever == "--release-build"))
        spec.pop("categories")
        msg = _spec_fault(tmp_path, lever, spec)
        assert "missing key" in msg and "spec.categories" in msg

    @pytest.mark.parametrize("bad", [2, "1", True, 1.0, None])
    def test_spec_bad_schema_version(self, tmp_path, lever, bad):
        msg = _spec_fault(
            tmp_path, lever,
            _buildable_spec(tmp_path, for_build=(lever == "--release-build"),
                            schema_version=bad),
        )
        assert "spec.schema_version" in msg

    def test_spec_destination_scope_public_refused(self, tmp_path, lever):
        """E2: anything but the exact private-internal scope refuses
        (mutant (a)'s intended kill)."""
        spec = _buildable_spec(
            tmp_path, for_build=(lever == "--release-build"),
            destination_scope="public",
        )
        msg = _spec_fault(tmp_path, lever, spec)
        assert "spec.destination_scope" in msg and "private-internal" in msg

    @pytest.mark.parametrize("bad", [[], ["a", "a"], ["ok", 3], "pycode", [None]])
    def test_spec_bad_categories(self, tmp_path, lever, bad):
        msg = _spec_fault(
            tmp_path, lever,
            _buildable_spec(tmp_path, for_build=(lever == "--release-build"),
                            categories=bad),
        )
        assert "spec.categories" in msg

    @pytest.mark.parametrize("bad", [
        [], [[]],
        [{"dataset_id": "org/a", "category": "pycode", "revision": "r", "rows": 1, "extra": 1}],
        [{"dataset_id": "", "category": "pycode", "revision": "r", "rows": 1}],
        [{"dataset_id": "org/a", "category": "pycode", "revision": "r", "rows": 0}],
        [{"dataset_id": "org/a", "category": "pycode", "revision": "r", "rows": True}],
        [{"dataset_id": "org/a", "category": "pycode", "revision": "r", "rows": 1.0}],
        [{"dataset_id": "org/a", "category": "pycode", "revision": "r", "rows": -2}],
        [{"dataset_id": "org/a", "category": "not-in-categories", "revision": "r", "rows": 1}],
        [{"dataset_id": "org/a", "category": "pycode", "revision": "r", "rows": 1},
         {"dataset_id": "org/a", "category": "pycode", "revision": "r", "rows": 2}],
        "not-a-list",
    ])
    def test_spec_bad_contributors(self, tmp_path, lever, bad):
        msg = _spec_fault(
            tmp_path, lever,
            _buildable_spec(tmp_path, for_build=(lever == "--release-build"),
                            approved_contributors=bad),
        )
        assert "spec.approved_contributors" in msg

    @pytest.mark.parametrize("bad", [
        "nope",
        {"nope": {"train.jsonl": "0" * 64}},
        {"pycode": {"other.jsonl": "0" * 64}},
        {"pycode": {"train.jsonl": "not-hex"}},
        {"pycode": {"train.jsonl": "0" * 63}},
        {"pycode": {"train.jsonl": "A" * 64}},
        {"pycode": {}},
    ])
    def test_spec_bad_expected_view_hashes(self, tmp_path, lever, bad):
        msg = _spec_fault(
            tmp_path, lever,
            _buildable_spec(tmp_path, for_build=(lever == "--release-build"),
                            expected_view_hashes=bad),
        )
        assert "spec.expected_view_hashes" in msg

    @pytest.mark.parametrize("bad", ["not-hex", "0" * 63, 123])
    def test_spec_bad_expected_manifest_pin(self, tmp_path, lever, bad):
        msg = _spec_fault(
            tmp_path, lever,
            _buildable_spec(tmp_path, for_build=(lever == "--release-build"),
                            expected_manifest_sha256=bad),
        )
        assert "spec.expected_manifest_sha256" in msg

    def test_spec_report_path_inside_package_refused(self, tmp_path, lever):
        spec = _buildable_spec(
            tmp_path, for_build=(lever == "--release-build"),
            report_path=str(tmp_path / "pkg" / "report.json"),
        )
        msg = _spec_fault(tmp_path, lever, spec)
        assert "spec.report_path" in msg and "inside" in msg


def test_spec_build_requires_source_config(tmp_path):
    spec = _buildable_spec(tmp_path, for_build=True)
    spec.pop("source_config")
    spec_path = tmp_path / "s.json"
    _atomic_write(spec_path, json.dumps(spec, indent=2) + "\n")
    with pytest.raises(ValueError) as excinfo:
        gh.run(["--release-build", str(spec_path)])
    assert "spec.source_config" in _assert_bounded(excinfo)


def test_spec_gate_rejects_source_config(tmp_path):
    """E2: `source_config` is a build-only key — on --release-gate it is
    an unknown key, not an accepted-and-ignored one."""
    spec = _buildable_spec(tmp_path, for_build=True)
    spec_path = tmp_path / "s.json"
    _atomic_write(spec_path, json.dumps(spec, indent=2) + "\n")
    with pytest.raises(ValueError) as excinfo:
        gh.run(["--release-gate", str(spec_path)])
    msg = _assert_bounded(excinfo)
    assert "unknown key" in msg and "spec.source_config" in msg


# ================================================ E1: help surface


def test_help_documents_both_levers():
    proc = subprocess.run(
        [sys.executable, str(Path(gh.__file__).resolve()), "--help"],
        capture_output=True, text=True, timeout=180,
        cwd=str(Path(gh.__file__).resolve().parent),
    )
    assert proc.returncode == 0
    assert "--release-build" in proc.stdout
    assert "--release-gate" in proc.stdout


# ================================================ E3: build happy path


def test_build_happy_path(tmp_path):
    built = _build_valid_package(tmp_path)
    pkg, src = built["pkg"], built["src"]
    report = _receipt(built["report"])
    assert report["status"] == "passed" and report["exit_code"] == 0
    assert report["issues"] == []
    assert report["schema_version"] == 1 and report["mode"] == "release-gate"
    assert report["destination_scope"] == "private-internal"
    assert report["approved_contributors"] == 2
    # frozen package layout
    assert (pkg / "release_config.yaml").is_file()
    assert (pkg / "harvester_state.db").is_file()
    assert (pkg / "release_package_manifest.json").is_file()
    cat_dir = pkg / "harvested_datasets" / DEFAULT_CAT
    for view in VIEW_NAMES:
        assert (cat_dir / view).is_file()
    # staging + provenance copied byte-exact for every approved contributor
    src_cat = src["out"] / DEFAULT_CAT
    src_staging = sorted((src_cat / "staging").iterdir())
    assert len(src_staging) == 4  # 2 contributors x (staging + sidecar)
    for f in src_staging:
        assert (cat_dir / "staging" / f.name).read_bytes() == f.read_bytes()
    # no temp build dirs left behind
    assert list(tmp_path.glob(".release-build-*")) == []
    # release_config.yaml: redacted api_key, absolute package paths,
    # only the spec categories, validate_config-valid
    pkg_cfg = yaml.safe_load((pkg / "release_config.yaml").read_text(encoding="utf-8"))
    assert pkg_cfg["harvester"]["local_llm"]["api_key"] == ""
    assert pkg_cfg["harvester"]["local_llm"]["model"] == "m"
    assert pkg_cfg["harvester"]["local_llm"]["base_url"] == "http://127.0.0.1:1/v1"
    assert Path(pkg_cfg["harvester"]["state_db"]) == (pkg / "harvester_state.db").resolve()
    assert Path(pkg_cfg["harvester"]["output_dir"]) == (pkg / "harvested_datasets").resolve()
    assert list(pkg_cfg["categories"]) == [DEFAULT_CAT]
    gh.validate_config(pkg_cfg)
    # manifest: exact fields, every package file except the manifest,
    # sorted posix paths, exact sha256/bytes
    manifest = json.loads((pkg / "release_package_manifest.json").read_text(encoding="utf-8"))
    assert manifest["schema_version"] == 1
    assert manifest["harvester_version"] == gh.HARVESTER_VERSION
    assert manifest["destination_scope"] == "private-internal"
    assert manifest["categories"] == [DEFAULT_CAT]
    assert isinstance(manifest["created_at"], str) and manifest["created_at"]
    actual_files = sorted(
        f.relative_to(pkg).as_posix() for f in pkg.rglob("*")
        if f.is_file() and f.name != "release_package_manifest.json"
    )
    assert [e["path"] for e in manifest["files"]] == actual_files
    for entry in manifest["files"]:
        p = pkg / entry["path"]
        assert gh._file_sha256(p) == entry["sha256"]
        assert p.stat().st_size == entry["bytes"]
    for view in VIEW_NAMES:
        mv = manifest["views"][DEFAULT_CAT][view]
        assert mv["exists"] is True
        assert mv["rows"] == len(_view_rows(pkg / "harvested_datasets", DEFAULT_CAT, view))
        assert mv["sha256"] == gh._file_sha256(cat_dir / view)
    assert manifest["contributors"] == [
        {"dataset_id": "org/alpha", "category": DEFAULT_CAT, "revision": "rev-alpha",
         "rows": 3, "views": ["eval.jsonl", "train.jsonl"]},
        {"dataset_id": "org/beta", "category": DEFAULT_CAT, "revision": "rev-beta",
         "rows": 2, "views": ["eval.jsonl", "train.jsonl"]},
    ]
    # package DB is a consistent backup (integrity ok)
    con = sqlite3.connect(str(pkg / "harvester_state.db"))
    try:
        assert con.execute("PRAGMA integrity_check").fetchone()[0] == "ok"
    finally:
        con.close()


def test_build_default_report_is_sibling_and_receipt_shape(tmp_path):
    built = _build_valid_package(tmp_path)
    report_path = Path(str(built["pkg"]) + ".release_gate_report.json")
    assert report_path.is_file()
    assert not (built["pkg"] / "release_gate_report.json").exists()
    raw = report_path.read_bytes()
    assert b"\r" not in raw  # UTF-8/LF
    report = json.loads(raw.decode("utf-8"))
    assert list(report.keys()) == [
        "schema_version", "mode", "generated_at", "harvester_version",
        "package_dir", "destination_scope", "status", "exit_code",
        "categories", "approved_contributors", "views", "manifest",
        "reconciliation", "export_gate", "split_integrity", "issues",
    ]
    assert list(report["manifest"].keys()) == [
        "sha256", "verified", "files_checked", "files_missing",
        "files_extra", "hash_mismatches",
    ]
    assert list(report["reconciliation"].keys()) == [
        "actual_contributors", "approved_contributors",
        "missing_contributors", "extra_contributors", "row_mismatches",
    ]
    assert list(report["export_gate"].keys()) == [
        "contributors_total", "contributors_blocked", "view_failures_total",
        "rows_considered", "contributors",
    ]
    assert list(report["split_integrity"].keys()) == [
        "ok", "train_hashes", "eval_hashes", "orphan_rows", "overlap",
        "ownership_mismatches",
    ]
    assert report["manifest"]["verified"] is True
    assert report["manifest"]["files_missing"] == []
    assert report["manifest"]["files_extra"] == []
    assert report["manifest"]["hash_mismatches"] == []
    assert report["split_integrity"]["ok"] is True
    assert report["export_gate"]["contributors_total"] == 2
    assert report["export_gate"]["contributors_blocked"] == 0
    assert all(c["verdict"] == "ALLOWED" for c in report["export_gate"]["contributors"])


def test_build_custom_report_path(tmp_path):
    src = _craft_source(tmp_path / "cand")
    pkg = tmp_path / "pkg"
    report = tmp_path / "reports" / "custom_report.json"
    spec = _write_spec(
        tmp_path / "spec.json", pkg, src["contributors"], src["cats"],
        source_config=src["cfg"], report_path=str(report),
    )
    assert gh.run(["--release-build", str(spec)]) == 0
    assert report.is_file()
    assert not Path(str(pkg) + ".release_gate_report.json").exists()
    assert _receipt(report)["status"] == "passed"


def test_build_two_categories(tmp_path):
    built = _build_valid_package(tmp_path, second_cat=True)
    pkg = built["pkg"]
    manifest = json.loads((pkg / "release_package_manifest.json").read_text(encoding="utf-8"))
    assert manifest["categories"] == ["pycode", "mathcode"]
    assert set(manifest["views"]) == {"pycode", "mathcode"}
    assert len(manifest["contributors"]) == 3
    report = _receipt(built["report"])
    assert report["status"] == "passed"
    assert report["approved_contributors"] == 3


def test_build_filters_unapproved_rows(tmp_path):
    """E3 + mutant (f)'s intended kill: the package views carry ONLY the
    approved contributors' rows, and staging/provenance are copied only
    for approved contributors."""
    src = _craft_source(tmp_path / "cand")
    pkg = tmp_path / "pkg"
    approved = [c for c in src["contributors"] if c["dataset_id"] == "org/alpha"]
    spec = _write_spec(tmp_path / "spec.json", pkg, approved, src["cats"],
                       source_config=src["cfg"])
    assert gh.run(["--release-build", str(spec)]) == 0
    out = pkg / "harvested_datasets"
    for view in VIEW_NAMES:
        rows = _view_rows(out, DEFAULT_CAT, view)
        assert rows, view
        assert all(r["source_dataset"] == "org/alpha" for r in rows)
    staging = sorted((out / DEFAULT_CAT / "staging").iterdir())
    assert len(staging) == 2  # alpha staging + sidecar only
    assert all("alpha" in f.name for f in staging)
    manifest = json.loads((pkg / "release_package_manifest.json").read_text(encoding="utf-8"))
    assert [c["dataset_id"] for c in manifest["contributors"]] == ["org/alpha"]
    report = _receipt(Path(str(pkg) + ".release_gate_report.json"))
    assert report["status"] == "passed" and report["issues"] == []


def test_build_leaves_source_untouched(tmp_path):
    src = _craft_source(tmp_path / "cand")
    before = _tree_hashes(src["root"])
    pkg = tmp_path / "pkg"
    spec = _write_spec(tmp_path / "spec.json", pkg, src["contributors"],
                       src["cats"], source_config=src["cfg"])
    assert gh.run(["--release-build", str(spec)]) == 0
    assert _tree_hashes(src["root"]) == before
    assert not Path(str(src["db"]) + ".lock").exists()


# ================================================ E3: build refusals


def _refusal(tmp_path, spec_kwargs, *, source=None, mutate=None):
    source = source or _craft_source(tmp_path / "cand")
    pkg = tmp_path / "pkg"
    spec = _write_spec(tmp_path / "spec.json", pkg, source["contributors"],
                       source["cats"], source_config=source["cfg"], **spec_kwargs)
    if mutate is not None:
        mutate(source)
    with pytest.raises(ValueError) as excinfo:
        gh.run(["--release-build", str(spec)])
    msg = _assert_bounded(excinfo)
    assert not pkg.exists()
    assert not Path(str(pkg) + ".release_gate_report.json").exists()
    assert list(tmp_path.glob(".release-build-*")) == []
    return msg


def test_build_refuses_nonempty_package_dir(tmp_path):
    pkg = tmp_path / "pkg"
    pkg.mkdir()
    (pkg / "stray.txt").write_text("x", encoding="utf-8")
    src = _craft_source(tmp_path / "cand")
    spec = _write_spec(tmp_path / "spec.json", pkg, src["contributors"],
                       src["cats"], source_config=src["cfg"])
    with pytest.raises(ValueError) as excinfo:
        gh.run(["--release-build", str(spec)])
    assert "not empty" in _assert_bounded(excinfo)
    assert (pkg / "stray.txt").exists()  # the pre-existing dir is untouched


def test_build_refuses_file_package_dir(tmp_path):
    pkg = tmp_path / "pkg"
    pkg.write_text("x", encoding="utf-8")
    src = _craft_source(tmp_path / "cand")
    spec = _write_spec(tmp_path / "spec.json", pkg, src["contributors"],
                       src["cats"], source_config=src["cfg"])
    with pytest.raises(ValueError) as excinfo:
        gh.run(["--release-build", str(spec)])
    assert "not empty" in _assert_bounded(excinfo)


def test_build_allows_empty_package_dir(tmp_path):
    pkg = tmp_path / "pkg"
    pkg.mkdir()
    src = _craft_source(tmp_path / "cand")
    spec = _write_spec(tmp_path / "spec.json", pkg, src["contributors"],
                       src["cats"], source_config=src["cfg"])
    assert gh.run(["--release-build", str(spec)]) == 0
    assert (pkg / "release_package_manifest.json").is_file()


def test_build_refuses_missing_source_config(tmp_path):
    src = _craft_source(tmp_path / "cand")
    pkg = tmp_path / "pkg"
    spec = _write_spec(tmp_path / "spec.json", pkg, src["contributors"],
                       src["cats"], source_config=tmp_path / "nope.yaml")
    with pytest.raises(ValueError) as excinfo:
        gh.run(["--release-build", str(spec)])
    assert "source config not found" in _assert_bounded(excinfo)
    assert not pkg.exists()
    assert list(tmp_path.glob(".release-build-*")) == []


def test_build_refuses_invalid_source_config(tmp_path):
    bad_cfg = tmp_path / "bad.yaml"
    bad_cfg.write_text("harvester:\n  top_k: 5\n  bogus_key: 1\n"
                       "categories:\n  pycode:\n    search_query: q\n"
                       "    modality: text\n", encoding="utf-8")
    src = _craft_source(tmp_path / "cand")
    pkg = tmp_path / "pkg"
    spec = _write_spec(tmp_path / "spec.json", pkg, src["contributors"],
                       src["cats"], source_config=bad_cfg)
    with pytest.raises(ValueError) as excinfo:
        gh.run(["--release-build", str(spec)])
    assert "source config invalid" in _assert_bounded(excinfo)
    assert not pkg.exists()


def test_build_refuses_missing_source_db(tmp_path):
    def drop_db(source):
        source["db"].unlink()
    msg = _refusal(tmp_path, {}, mutate=drop_db)
    assert "source state DB not found" in msg


def test_build_refuses_malformed_source_view(tmp_path):
    def corrupt(source):
        p = source["out"] / DEFAULT_CAT / "train.jsonl"
        p.write_text(p.read_text(encoding="utf-8") + "not json\n", encoding="utf-8")
    msg = _refusal(tmp_path, {}, mutate=corrupt)
    assert "failed strict scan" in msg and "train.jsonl" in msg


def test_build_refuses_missing_source_view(tmp_path):
    def drop(source):
        (source["out"] / DEFAULT_CAT / "eval.jsonl").unlink()
    msg = _refusal(tmp_path, {}, mutate=drop)
    assert "failed strict scan" in msg and "eval.jsonl" in msg


def test_build_refuses_unknown_spec_category(tmp_path):
    src = _craft_source(tmp_path / "cand")
    pkg = tmp_path / "pkg"
    contributors = [dict(c, category="not-a-category") for c in src["contributors"]]
    spec = _write_spec(tmp_path / "spec.json", pkg, contributors,
                       ["not-a-category"], source_config=src["cfg"])
    with pytest.raises(ValueError) as excinfo:
        gh.run(["--release-build", str(spec)])
    assert "absent from the source config" in _assert_bounded(excinfo)


def test_build_locked_returns_2_nothing_built(tmp_path):
    src = _craft_source(tmp_path / "cand")
    pkg = tmp_path / "pkg"
    spec = _write_spec(tmp_path / "spec.json", pkg, src["contributors"],
                       src["cats"], source_config=src["cfg"])
    lock_path = gh._run_lock_path({"state_db": str(src["db"])})
    assert gh._acquire_run_lock(lock_path, "test-holder")
    try:
        assert gh.run(["--release-build", str(spec)]) == gh.RUN_EXIT_LOCKED
    finally:
        gh._release_run_lock(lock_path)
    assert not pkg.exists()
    assert not Path(str(pkg) + ".release_gate_report.json").exists()
    assert list(tmp_path.glob(".release-build-*")) == []


# ================================================ E4: gate blocked matrix


def _blocked_gate(tmp_path, pkg, contributors, cats, **overrides) -> Dict[str, Any]:
    spec = _gate_spec(tmp_path, pkg, contributors, cats, **overrides)
    rc = gh.run(["--release-gate", str(spec)])
    assert rc == gh.RUN_EXIT_EXPORT_BLOCKED
    report = _receipt(Path(str(pkg) + ".release_gate_report.json"))
    assert report["status"] == "blocked"
    assert report["exit_code"] == gh.RUN_EXIT_EXPORT_BLOCKED
    return report


def test_gate_blocks_tampered_view_bytes(tmp_path):
    built = _build_valid_package(tmp_path)
    pkg = built["pkg"]
    view = pkg / "harvested_datasets" / DEFAULT_CAT / "train.jsonl"
    view.write_text(view.read_text(encoding="utf-8") + "\n", encoding="utf-8")
    report = _blocked_gate(tmp_path, pkg, built["contributors"], built["cats"])
    assert any(i.startswith("HASH_MISMATCH:") for i in report["issues"])
    assert any(i.startswith("VIEW_HASH_MISMATCH:") for i in report["issues"])
    assert report["manifest"]["verified"] is False


def test_gate_blocks_manifest_views_mismatch(tmp_path):
    built = _build_valid_package(tmp_path)
    pkg = built["pkg"]
    manifest_path = pkg / "release_package_manifest.json"
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    manifest["views"][DEFAULT_CAT]["train.jsonl"]["rows"] += 1
    _atomic_write(manifest_path, json.dumps(manifest, indent=2) + "\n")
    report = _blocked_gate(tmp_path, pkg, built["contributors"], built["cats"])
    assert any(i.startswith("VIEW_HASH_MISMATCH:") for i in report["issues"])


def test_gate_blocks_extra_file(tmp_path):
    built = _build_valid_package(tmp_path)
    (built["pkg"] / "stray.txt").write_text("x", encoding="utf-8")
    report = _blocked_gate(tmp_path, built["pkg"], built["contributors"], built["cats"])
    assert any(i.startswith("EXTRA_FILE:") for i in report["issues"])
    assert report["manifest"]["files_extra"] == ["stray.txt"]


def test_gate_blocks_missing_file(tmp_path):
    built = _build_valid_package(tmp_path)
    staging = sorted((built["pkg"] / "harvested_datasets" / DEFAULT_CAT / "staging").iterdir())
    staging[0].unlink()
    report = _blocked_gate(tmp_path, built["pkg"], built["contributors"], built["cats"])
    assert any(i.startswith("MISSING_FILE:") for i in report["issues"])


def test_gate_blocks_expected_view_hash_pin_wrong(tmp_path):
    built = _build_valid_package(tmp_path)
    report = _blocked_gate(
        tmp_path, built["pkg"], built["contributors"], built["cats"],
        expected_view_hashes={DEFAULT_CAT: {"train.jsonl": "0" * 64}},
    )
    assert any(i.startswith("EXPECTED_VIEW_HASH_MISMATCH:") for i in report["issues"])


def test_gate_passes_with_correct_pins(tmp_path):
    built = _build_valid_package(tmp_path)
    pkg = built["pkg"]
    manifest_sha = gh._file_sha256(pkg / "release_package_manifest.json")
    view_hashes = {
        DEFAULT_CAT: {
            view: gh._file_sha256(pkg / "harvested_datasets" / DEFAULT_CAT / view)
            for view in VIEW_NAMES
        }
    }
    spec = _gate_spec(tmp_path, pkg, built["contributors"], built["cats"],
                      expected_view_hashes=view_hashes,
                      expected_manifest_sha256=manifest_sha)
    assert gh.run(["--release-gate", str(spec)]) == 0
    assert _receipt(Path(str(pkg) + ".release_gate_report.json"))["status"] == "passed"


def test_gate_blocks_expected_manifest_pin_wrong(tmp_path):
    built = _build_valid_package(tmp_path)
    report = _blocked_gate(
        tmp_path, built["pkg"], built["contributors"], built["cats"],
        expected_manifest_sha256="0" * 64,
    )
    assert any(i.startswith("EXPECTED_MANIFEST_MISMATCH:") for i in report["issues"])


def test_gate_blocks_unresolved_contributor(tmp_path):
    """E4 check 4: a contributor whose license is not allowlisted blocks
    (build returns 3; the gate receipt names the verdict)."""
    src = _craft_source(tmp_path / "cand", beta_license="gpl-3.0")
    pkg = tmp_path / "pkg"
    spec = _write_spec(tmp_path / "spec.json", pkg, src["contributors"],
                      src["cats"], source_config=src["cfg"])
    assert gh.run(["--release-build", str(spec)]) == gh.RUN_EXIT_EXPORT_BLOCKED
    build_report = _receipt(Path(str(pkg) + ".release_gate_report.json"))
    assert build_report["status"] == "blocked"
    assert any(i.startswith("EXPORT_GATE_BLOCKED:") for i in build_report["issues"])
    beta = [c for c in build_report["export_gate"]["contributors"]
            if c["dataset_id"] == "org/beta"]
    assert beta and beta[0]["verdict"] == "BLOCKED"
    assert beta[0]["reason"] == "LICENSE_NOT_ALLOWED"
    # a re-run of the bare gate reproduces the block
    report = _blocked_gate(tmp_path, pkg, src["contributors"], src["cats"])
    assert any(i.startswith("EXPORT_GATE_BLOCKED:") for i in report["issues"])


def test_gate_blocks_view_failure(tmp_path):
    built = _build_valid_package(tmp_path)
    pkg = built["pkg"]
    view = pkg / "harvested_datasets" / DEFAULT_CAT / "train.jsonl"
    view.write_text("this is not json\n", encoding="utf-8")
    report = _blocked_gate(tmp_path, pkg, built["contributors"], built["cats"])
    assert any(i.startswith("VIEW_FAILURE:") and "MALFORMED_JSONL" in i
               for i in report["issues"])


def test_gate_blocks_empty_view(tmp_path):
    """E4 check 5 + mutant (b)'s intended kill: a category view with zero
    rows blocks even when the manifest is rebuilt consistently, so the
    nonempty-count check is the ONLY thing that fires on the count."""
    built = _build_valid_package(tmp_path)
    pkg = built["pkg"]
    (pkg / "harvested_datasets" / DEFAULT_CAT / "eval.jsonl").write_text(
        "", encoding="utf-8")
    _rebuild_manifest(pkg, built["cats"])
    report = _blocked_gate(tmp_path, pkg, built["contributors"], built["cats"])
    assert any(i.startswith("EMPTY_VIEW:") for i in report["issues"])
    assert report["issues"] == sorted(report["issues"])


def test_gate_blocks_missing_approved_contributor(tmp_path):
    built = _build_valid_package(tmp_path)
    extra_approved = built["contributors"] + [
        {"dataset_id": "org/delta", "category": DEFAULT_CAT,
         "revision": "rev-delta", "rows": 1},
    ]
    report = _blocked_gate(tmp_path, built["pkg"], extra_approved, built["cats"])
    assert any(i.startswith("MISSING_CONTRIBUTOR:") for i in report["issues"])
    missing = report["reconciliation"]["missing_contributors"]
    assert missing == [{"dataset_id": "org/delta", "category": DEFAULT_CAT,
                        "revision": "rev-delta"}]


def test_gate_blocks_extra_contributor(tmp_path):
    """E4 check 6 + mutant (d)'s intended kill: an unapproved contributor
    present in the package views is EXTRA and blocks."""
    built = _build_valid_package(tmp_path)
    only_alpha = [c for c in built["contributors"] if c["dataset_id"] == "org/alpha"]
    report = _blocked_gate(tmp_path, built["pkg"], only_alpha, built["cats"])
    assert any(i.startswith("EXTRA_CONTRIBUTOR:") for i in report["issues"])
    assert report["reconciliation"]["extra_contributors"] == [
        {"dataset_id": "org/beta", "category": DEFAULT_CAT, "revision": "rev-beta"}
    ]


def test_gate_blocks_wrong_revision(tmp_path):
    built = _build_valid_package(tmp_path)
    wrong = [dict(c) for c in built["contributors"]]
    wrong[0] = dict(wrong[0], revision="rev-wrong")
    report = _blocked_gate(tmp_path, built["pkg"], wrong, built["cats"])
    codes = [i.split(":")[0] for i in report["issues"]]
    assert "MISSING_CONTRIBUTOR" in codes and "EXTRA_CONTRIBUTOR" in codes


def test_gate_blocks_rows_mismatch(tmp_path):
    built = _build_valid_package(tmp_path)
    wrong_rows = [dict(c) for c in built["contributors"]]
    wrong_rows[0] = dict(wrong_rows[0], rows=99)
    report = _blocked_gate(tmp_path, built["pkg"], wrong_rows, built["cats"])
    assert any(i.startswith("ROW_MISMATCH:") for i in report["issues"])
    assert report["reconciliation"]["row_mismatches"] == [
        {"dataset_id": "org/alpha", "category": DEFAULT_CAT,
         "revision": "rev-alpha", "approved_rows": 99, "actual_rows": 3}
    ]


def test_gate_blocks_split_leak(tmp_path):
    """E4 check 7a + mutant (c)'s intended kill: the same full_code in
    train and eval is a leak and blocks."""
    src = _craft_source(tmp_path / "cand", leak=True)
    pkg = tmp_path / "pkg"
    spec = _write_spec(tmp_path / "spec.json", pkg, src["contributors"],
                      src["cats"], source_config=src["cfg"])
    assert gh.run(["--release-build", str(spec)]) == gh.RUN_EXIT_EXPORT_BLOCKED
    report = _blocked_gate(tmp_path, pkg, src["contributors"], src["cats"])
    assert any(i.startswith("SPLIT_LEAK:") for i in report["issues"])
    assert report["split_integrity"]["overlap"] >= 1
    assert report["split_integrity"]["ok"] is False


def test_gate_blocks_split_ownership_missing(tmp_path):
    """E4 check 7b: a view row whose content hash has NO content_index
    claim fails closed."""
    src = _craft_source(tmp_path / "cand", unclaimed=True)
    pkg = tmp_path / "pkg"
    spec = _write_spec(tmp_path / "spec.json", pkg, src["contributors"],
                      src["cats"], source_config=src["cfg"])
    assert gh.run(["--release-build", str(spec)]) == gh.RUN_EXIT_EXPORT_BLOCKED
    report = _blocked_gate(tmp_path, pkg, src["contributors"], src["cats"])
    assert any(i.startswith("SPLIT_OWNERSHIP:") for i in report["issues"])
    assert report["split_integrity"]["ownership_mismatches"] >= 1


def test_gate_blocks_split_ownership_mismatch(tmp_path):
    """E4 check 7b: a content_index claim whose split contradicts the
    view the row sits in is a failure."""
    src = _craft_source(tmp_path / "cand", flip_ownership=True)
    pkg = tmp_path / "pkg"
    spec = _write_spec(tmp_path / "spec.json", pkg, src["contributors"],
                      src["cats"], source_config=src["cfg"])
    assert gh.run(["--release-build", str(spec)]) == gh.RUN_EXIT_EXPORT_BLOCKED
    report = _blocked_gate(tmp_path, pkg, src["contributors"], src["cats"])
    assert any(i.startswith("SPLIT_OWNERSHIP:") for i in report["issues"])


def test_gate_blocks_manifest_public_scope(tmp_path):
    built = _build_valid_package(tmp_path)
    pkg = built["pkg"]
    manifest_path = pkg / "release_package_manifest.json"
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    manifest["destination_scope"] = "public"
    _atomic_write(manifest_path, json.dumps(manifest, indent=2) + "\n")
    report = _blocked_gate(tmp_path, pkg, built["contributors"], built["cats"])
    assert any(i.startswith("DESTINATION_SCOPE:") for i in report["issues"])


def test_gate_blocks_tampered_release_config(tmp_path):
    """E4 check 1 + mutant (e)'s intended kill: a tampered package file
    that stays config-valid is caught by the manifest sha256 check."""
    built = _build_valid_package(tmp_path)
    pkg = built["pkg"]
    cfg_path = pkg / "release_config.yaml"
    cfg = yaml.safe_load(cfg_path.read_text(encoding="utf-8"))
    cfg["harvester"]["local_llm"]["api_key"] = "tampered-secret"
    cfg_path.write_text(yaml.safe_dump(cfg, sort_keys=False), encoding="utf-8",
                        newline="\n")
    report = _blocked_gate(tmp_path, pkg, built["contributors"], built["cats"])
    assert any(
        i.startswith("HASH_MISMATCH:") and i.endswith("release_config.yaml")
        for i in report["issues"]
    )


# ================================================ E4: preconditions (ValueError)


def _gate_precondition_fault(tmp_path, mutate) -> str:
    built = _build_valid_package(tmp_path)
    pkg = built["pkg"]
    # clear the BUILD's receipt so its absence proves the refused gate
    # run wrote nothing
    Path(str(pkg) + ".release_gate_report.json").unlink()
    mutate(pkg)
    spec = _gate_spec(tmp_path, pkg, built["contributors"], built["cats"])
    with pytest.raises(ValueError) as excinfo:
        gh.run(["--release-gate", str(spec)])
    msg = _assert_bounded(excinfo)
    assert not Path(str(pkg) + ".release_gate_report.json").exists()
    return msg


def test_gate_refuses_missing_package_dir(tmp_path):
    src = _craft_source(tmp_path / "cand")
    spec = _gate_spec(tmp_path, tmp_path / "no_such_pkg", src["contributors"],
                      src["cats"])
    with pytest.raises(ValueError) as excinfo:
        gh.run(["--release-gate", str(spec)])
    assert "package_dir not found" in _assert_bounded(excinfo)


def test_gate_refuses_missing_release_config(tmp_path):
    def drop(pkg):
        (pkg / "release_config.yaml").unlink()
    assert "release_config.yaml missing" in _gate_precondition_fault(tmp_path, drop)


def test_gate_refuses_invalid_release_config(tmp_path):
    def corrupt(pkg):
        (pkg / "release_config.yaml").write_text("bogus: 1\n", encoding="utf-8")
    assert "invalid" in _gate_precondition_fault(tmp_path, corrupt)


def test_gate_refuses_missing_manifest(tmp_path):
    def drop(pkg):
        (pkg / "release_package_manifest.json").unlink()
    assert "release_package_manifest.json missing" in _gate_precondition_fault(tmp_path, drop)


def test_gate_refuses_invalid_manifest_json(tmp_path):
    def corrupt(pkg):
        (pkg / "release_package_manifest.json").write_text("{oops", encoding="utf-8")
    assert "invalid JSON" in _gate_precondition_fault(tmp_path, corrupt)


def test_gate_refuses_non_object_manifest(tmp_path):
    def corrupt(pkg):
        (pkg / "release_package_manifest.json").write_text("[1]", encoding="utf-8")
    assert "JSON object" in _gate_precondition_fault(tmp_path, corrupt)


def test_gate_refuses_missing_state_db(tmp_path):
    def drop(pkg):
        (pkg / "harvester_state.db").unlink()
    assert "harvester_state.db missing" in _gate_precondition_fault(tmp_path, drop)


# ================================================ E4: read-only guarantee


def test_gate_never_mutates_package(tmp_path):
    built = _build_valid_package(tmp_path)
    pkg = built["pkg"]
    before = _tree_hashes(pkg)
    spec = _gate_spec(tmp_path, pkg, built["contributors"], built["cats"])
    assert gh.run(["--release-gate", str(spec)]) == 0
    assert _tree_hashes(pkg) == before
    assert not list(pkg.rglob("*.lock"))
    assert not (pkg / "release_gate_report.json").exists()
    # a BLOCKED gate is equally read-only
    before2 = _tree_hashes(pkg)
    (pkg / "harvested_datasets" / DEFAULT_CAT / "train.jsonl").write_text(
        "corrupt\n", encoding="utf-8")
    tampered = _tree_hashes(pkg)
    spec2 = _gate_spec(tmp_path, pkg, built["contributors"], built["cats"])
    assert gh.run(["--release-gate", str(spec2)]) == gh.RUN_EXIT_EXPORT_BLOCKED
    assert _tree_hashes(pkg) == tampered
    assert _tree_hashes(pkg) != before2
    assert not list(pkg.rglob("*.lock"))


def test_gate_rerun_on_built_package_passes(tmp_path):
    built = _build_valid_package(tmp_path)
    pkg = built["pkg"]
    snapshot = _tree_hashes(pkg)
    spec = _gate_spec(tmp_path, pkg, built["contributors"], built["cats"])
    assert gh.run(["--release-gate", str(spec)]) == 0
    assert _receipt(Path(str(pkg) + ".release_gate_report.json"))["status"] == "passed"
    assert _tree_hashes(pkg) == snapshot


# ================================================ E7: falsification mutants
#
# Six copy-based mutants: each takes a throwaway tmp_path copy of the
# module (text-mutated at its UNIQUE "DBF-G4-RELEASE-GATE anchor X"
# comment) plus a copy of THIS test file, proves the mutated module
# still imports (the kill is behavioral, never a SyntaxError), then runs
# the mutant's INTENDED test against the mutated copy and requires it to
# FAIL (killed). The pristine control runs all six intended tests
# against an unmutated copy and requires them green.


MUTANTS = [
    {
        "id": "a-public-scope",
        "replacements": [(
            "# DBF-G4-RELEASE-GATE anchor A (destination-scope refusal)\n"
            '    if raw.get("destination_scope") != RELEASE_DESTINATION_SCOPE:',
            "# DBF-G4-RELEASE-GATE anchor A (destination-scope refusal)\n"
            '    if False and raw.get("destination_scope") != RELEASE_DESTINATION_SCOPE:',
        )],
        "k_expr": "destination_scope_public_refused",
    },
    {
        "id": "b-skip-nonempty",
        "replacements": [(
            "# DBF-G4-RELEASE-GATE anchor B (nonempty-view enforcement)\n"
            '            if not entry["exists"] or entry["rows"] <= 0:',
            "# DBF-G4-RELEASE-GATE anchor B (nonempty-view enforcement)\n"
            '            if False and (not entry["exists"] or entry["rows"] <= 0):',
        )],
        "k_expr": "blocks_empty_view",
    },
    {
        "id": "c-skip-split-leak",
        "replacements": [(
            "# DBF-G4-RELEASE-GATE anchor C (train/eval split-leak enforcement)\n"
            "    if overlap:",
            "# DBF-G4-RELEASE-GATE anchor C (train/eval split-leak enforcement)\n"
            "    if False and overlap:",
        )],
        "k_expr": "blocks_split_leak",
    },
    {
        "id": "d-skip-reconciliation",
        "replacements": [(
            "# DBF-G4-RELEASE-GATE anchor D (approved-ledger reconciliation)\n"
            "    missing = sorted(k for k in approved_map if k not in actual_map)\n"
            "    extra = sorted(k for k in actual_map if k not in approved_map)",
            "# DBF-G4-RELEASE-GATE anchor D (approved-ledger reconciliation)\n"
            "    missing = []\n"
            "    extra = []",
        )],
        "k_expr": "blocks_extra_contributor",
    },
    {
        "id": "e-skip-manifest-hash",
        "replacements": [(
            "# DBF-G4-RELEASE-GATE anchor E (manifest sha256 verification)\n"
            '            if (_file_sha256(p) != entry["sha256"]) or (\n'
            '                p.stat().st_size != entry["bytes"]\n'
            "            ):",
            "# DBF-G4-RELEASE-GATE anchor E (manifest sha256 verification)\n"
            '            if False and ((_file_sha256(p) != entry["sha256"]) or (\n'
            '                p.stat().st_size != entry["bytes"]\n'
            "            )):",
        )],
        "k_expr": "blocks_tampered_release_config",
    },
    {
        "id": "f-unfiltered-build",
        "replacements": [(
            "# DBF-G4-RELEASE-GATE anchor F (approved-only view filter)\n"
            "                    if key in approved_keys:",
            "# DBF-G4-RELEASE-GATE anchor F (approved-only view filter)\n"
            "                    if True:",
        )],
        "k_expr": "filters_unapproved_rows",
    },
]

CONTROL_K = " or ".join(m["k_expr"] for m in MUTANTS)


def _apply_mutations(module_src: str, replacements: List[Tuple[str, str]]) -> str:
    for old, new in replacements:
        assert module_src.count(old) == 1, f"mutation anchor not unique: {old!r}"
        module_src = module_src.replace(old, new)
    return module_src


def _run_pytest_in_copy(tmp_path: Path, module_src: str, k_expr: str,
                        label: str) -> subprocess.CompletedProcess:
    root = tmp_path / label
    (root / "tests").mkdir(parents=True)
    (root / "gemma_dataset_harvester.py").write_text(
        module_src, encoding="utf-8", newline="\n")
    shutil.copy2(Path(__file__), root / "tests" / "test_release_gate.py")
    env = {k: v for k, v in os.environ.items() if k != "PYTEST_ADDOPTS"}
    smoke = subprocess.run(
        [sys.executable, "-c", "import gemma_dataset_harvester"],
        cwd=str(root), capture_output=True, text=True, env=env, timeout=300,
    )
    assert smoke.returncode == 0, (
        "mutated module must import cleanly (a SyntaxError is not a kill):\n"
        + smoke.stderr[-1500:]
    )
    return subprocess.run(
        [sys.executable, "-m", "pytest", "-q", "-p", "no:cacheprovider",
         str(root / "tests" / "test_release_gate.py"), "-k", k_expr],
        cwd=str(root), capture_output=True, text=True, env=env, timeout=900,
    )


def test_mutant_control_pristine_green(tmp_path):
    """E7 control: an UNMUTATED copy of the module passes all six
    intended tests (seven ids — the public-scope kill runs on both
    levers), proving the kills below are mutant kills, not environment
    noise."""
    module_src = Path(gh.__file__).resolve().read_text(encoding="utf-8")
    proc = _run_pytest_in_copy(tmp_path, module_src, CONTROL_K, "control")
    assert proc.returncode == 0, proc.stdout[-3000:] + proc.stderr[-2000:]
    assert "7 passed" in proc.stdout, proc.stdout[-2000:]


@pytest.mark.parametrize("mutant", MUTANTS, ids=[m["id"] for m in MUTANTS])
def test_mutant_killed_by_intended_test(tmp_path, mutant):
    """E7: each mutant is KILLED by its intended test — the mutated copy
    imports cleanly and the intended test FAILS against it."""
    module_src = Path(gh.__file__).resolve().read_text(encoding="utf-8")
    module_src = _apply_mutations(module_src, mutant["replacements"])
    proc = _run_pytest_in_copy(
        tmp_path, module_src, mutant["k_expr"], f"mutant_{mutant['id']}"
    )
    assert proc.returncode != 0, (
        f"mutant {mutant['id']} SURVIVED its intended test"
        f" ({mutant['k_expr']}):\n{proc.stdout[-2000:]}"
    )
