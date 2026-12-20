#!/usr/bin/env python
"""Independent executable QA probe for DBF-G4-RELEASE-GATE (iteration 1).

Run from the Harvester repo root:
    python qa_qc/reports/DBF-G4-RELEASE-GATE_iter1_qa_evidence/probe_g4.py

Self-contained synthetic candidates (no network/LLM). Covers battery/fences/
scope/docs, lever-guard + pre-config dispatch, strict spec validation matrix,
build happy path (layout, filtered views, staging/provenance copies, DB backup,
redacted config, manifest), build refusals/lock, gate happy path + read-only
package guarantee + receipt exactness, blocked matrix (tamper/hash/pins/scope/
export gate/ledger/empty/split leak/ownership/orphan/relocation), precondition
ValueErrors, six independent copy-based mutants + pristine control. Prints
PASS/FAIL per check; exits 0 only if all pass.
"""

from __future__ import annotations

import ast
import hashlib
import json
import os
import shutil
import sqlite3
import subprocess
import sys
import tempfile
from pathlib import Path

import yaml

REPO = Path(__file__).resolve().parents[3]
BASE = "82b2e1b"
CHANGED = ["README.md", "gemma_dataset_harvester.py", "tests/test_lever_guard.py"]
NEW_CORE = ["handoffs/DBF-G4-RELEASE-GATE_operator_handoff.md", "tests/test_release_gate.py"]
SECRET = "SUPER-SECRET-KEY-123"
RECEIPT_KEYS = [
    "schema_version", "mode", "generated_at", "harvester_version", "package_dir",
    "destination_scope", "status", "exit_code", "categories", "approved_contributors",
    "views", "manifest", "reconciliation", "export_gate", "split_integrity", "issues",
]

RESULTS: list[tuple[str, bool, str]] = []


def check(name: str, ok: bool, detail: str = "") -> bool:
    RESULTS.append((name, bool(ok), detail))
    print(("PASS  " if ok else "FAIL  ") + name + (("  -- " + detail) if detail else ""))
    return bool(ok)


def run(argv: list[str], cwd: Path | None = None) -> subprocess.CompletedProcess:
    return subprocess.run(argv, cwd=str(cwd) if cwd else str(REPO), capture_output=True, text=True)


def git(*args: str) -> subprocess.CompletedProcess:
    return run(["git", *args], cwd=REPO)


def sha256_bytes(raw: bytes) -> str:
    return hashlib.sha256(raw).hexdigest()


def sha256_file(path: Path) -> str:
    return sha256_bytes(path.read_bytes())


def snapshot_tree(root: Path) -> dict[str, bytes]:
    out: dict[str, bytes] = {}
    if root.is_dir():
        for p in sorted(root.rglob("*")):
            if p.is_file():
                out[p.relative_to(root).as_posix()] = p.read_bytes()
    return out


def restore_tree(root: Path, snapshot: dict[str, bytes]) -> None:
    if root.exists():
        for p in sorted(root.rglob("*"), reverse=True):
            if p.is_file() and p.relative_to(root).as_posix() not in snapshot:
                p.unlink()
            elif p.is_dir():
                try:
                    p.rmdir()
                except OSError:
                    pass
    root.mkdir(parents=True, exist_ok=True)
    for rel, data in snapshot.items():
        p = root / rel
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_bytes(data)


def main() -> int:
    sys.path.insert(0, str(REPO))
    import gemma_dataset_harvester as gh

    # ---------------------------------------------- 0 battery / fences / docs
    p = run([sys.executable, "-m", "pytest", "tests", "-q"], cwd=REPO)
    lines = [ln.strip() for ln in p.stdout.splitlines() if ln.strip()]
    tail = lines[-1] if lines else ""
    ok_battery = p.returncode == 0 and "1438 passed" in tail and "1 skipped" in tail and "failed" not in tail
    check("battery: pytest suite passes (>=1438 passed, 1 skipped, no failures)", ok_battery, tail)
    p = run([sys.executable, "-m", "pyflakes", "gemma_dataset_harvester.py", "tests"], cwd=REPO)
    check("battery: pyflakes 0", p.returncode == 0 and not p.stdout.strip(), f"exit={p.returncode}")
    p = run([sys.executable, str(REPO / "gemma_dataset_harvester.py"), "--help"], cwd=REPO)
    check("battery: --help exits 0 and documents --release-build/--release-gate",
          p.returncode == 0 and "--release-build" in p.stdout and "--release-gate" in p.stdout)
    check("battery: HARVESTER_VERSION/SCHEMA_VERSION unchanged",
          gh.HARVESTER_VERSION == "0.10.0-exec1c" and gh.SCHEMA_VERSION == 11,
          f"{gh.HARVESTER_VERSION}/{gh.SCHEMA_VERSION}")
    p = git("diff", BASE, "--name-only", "--", "pyproject.toml", "requirements.txt", "docs")
    check("fences: pyproject/requirements/docs untouched vs base",
          p.returncode == 0 and not p.stdout.strip(), p.stdout.strip()[:120])
    p = git("diff", BASE, "--name-only", "--", "handoffs")
    handoff_changed = sorted(ln for ln in p.stdout.splitlines() if ln.strip())
    check("fences: only G4 evidence/dispatch files changed under handoffs/ (committed or working tree)",
          all(ln.startswith("handoffs/DBF-G4-RELEASE-GATE_") for ln in handoff_changed),
          str(handoff_changed))
    p = git("status", "--porcelain", "-uall")
    status_lines = [ln for ln in p.stdout.splitlines() if ln.strip()]
    modified_wt = sorted(ln[3:] for ln in status_lines if ln[:2].strip() == "M")
    untracked_wt = sorted(ln[3:] for ln in status_lines if ln.startswith("??"))
    core_untracked = [x for x in untracked_wt if x in NEW_CORE]
    evidence_untracked = [x for x in untracked_wt if x.startswith("qa_qc/reports/DBF-G4-RELEASE-GATE_")]
    check("scope: working-tree modified set == expected; new files + G4 evidence untracked",
          modified_wt == sorted(CHANGED) and sorted(core_untracked) == sorted(NEW_CORE)
          and len(core_untracked) + len(evidence_untracked) == len(untracked_wt),
          f"modified={modified_wt} untracked={untracked_wt}")
    p = git("diff", BASE, "--name-only", "--", "tests")
    tests_changed = sorted(ln for ln in p.stdout.splitlines() if ln.strip())
    check("test integrity: only tests/test_lever_guard.py modified (+ new test_release_gate.py)",
          tests_changed == ["tests/test_lever_guard.py"]
          and git("cat-file", "-e", f"{BASE}:tests/test_release_gate.py").returncode != 0,
          str(tests_changed))

    def test_funcs(src: str) -> dict[str, str]:
        tree = ast.parse(src)
        return {n.name: ast.dump(n, include_attributes=False) for n in tree.body
                if isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef)) and n.name.startswith("test_")}

    base_src = subprocess.run(["git", "show", f"{BASE}:tests/test_lever_guard.py"], cwd=str(REPO),
                              capture_output=True).stdout.decode("utf-8")
    cur_src = (REPO / "tests/test_lever_guard.py").read_text(encoding="utf-8")
    bf, cf = test_funcs(base_src), test_funcs(cur_src)
    removed = sorted(set(bf) - set(cf))
    check("test integrity: no existing test_lever_guard test function removed", not removed, str(removed))
    base_txt = base_src
    anchors_kept = all(a in cur_src for a in (
        "MULTI = [", "DEAD_WITH_ACTION = [", "def test_multi_action_refuses_pre_work_nothing_executed",
        "def test_dead_modifier_with_action_refuses", "def test_harvest_knob_with_action_refuses",
    ))
    check("test integrity: existing lever-guard refusal matrices remain present", anchors_kept)
    p = git("-C", r"C:\Git\Corpus Architect", "status", "--porcelain")
    check("fences: CA repo clean", not p.stdout.strip(), p.stdout.strip()[:100])
    crs = {}
    for rel in CHANGED + NEW_CORE + ["qa_qc/reports/DBF-G4-RELEASE-GATE_iter1_coder.md"]:
        if (REPO / rel).exists():
            crs[rel] = (REPO / rel).read_bytes().count(b"\r")
    check("EOL: CR=0 on every changed/new file", all(v == 0 for v in crs.values()),
          str({k: v for k, v in crs.items() if v}))
    readme = (REPO / "README.md").read_text(encoding="utf-8")
    check("docs: README mentions both release levers and exit 3 release blocking",
          "--release-build" in readme and "--release-gate" in readme
          and ("exit `3`" in readme or "exit 3" in readme or "exit `3`" in readme.replace("`", "`")))
    opdoc = (REPO / "handoffs/DBF-G4-RELEASE-GATE_operator_handoff.md").read_text(encoding="utf-8")
    op_low = opdoc.lower()
    check("docs: operator handoff covers workflow/exit codes/scope/immutability/export-check/ledger/receipt",
          all(k in op_low for k in ("private-internal", "exit", "frozen", "immutab", "export-check",
                                    "receipt", "issues", "approved", "release-gate", "release-build"))
          and ("--release-gate" in opdoc and "--release-build" in opdoc))

    # ---------------------------------------------- fixture builder (own)
    def rec(ds: str, rev: str, tag: str, code: str | None = None, include_code: bool = True) -> dict:
        item = {"source_dataset": ds, "sha": rev, "header": f"# {tag}"}
        if include_code:
            item["full_code"] = code if code is not None else f"def {tag}():\n    return {tag!r}\n"
        return item

    def write_source_config(path: Path, out_dir: Path, db_path: Path, cats: list[str]) -> None:
        text = yaml.safe_dump({
            "harvester": {
                "top_k": 5, "max_samples_per_dataset": 50, "eval_holdout_ratio": 0.1,
                "output_dir": out_dir.as_posix(), "state_db": db_path.as_posix(),
                "local_llm": {"model": "probe-model", "base_url": "http://127.0.0.1:1/v1", "api_key": SECRET},
                "license_allowlist": ["mit"], "license_missing_policy": "block",
            },
            "categories": {cat: {"search_query": f"{cat} probe", "modality": "text"} for cat in cats},
        }, sort_keys=False)
        path.write_text(text, encoding="utf-8", newline="\n")

    def sidecar(ds: str, rev: str, staged_count: int, staging_path: Path) -> dict:
        return {
            "schema": gh.PROVENANCE_SCHEMA_VERSION, "dataset_id": ds, "revision": rev,
            "split": "train", "split_role": "train", "config": None,
            "source_row_locator": gh._SOURCE_ROW_LOCATOR, "rows_scanned": staged_count,
            "records_staged": staged_count, "quarantined_staged": 0, "scan_truncated": False,
            "transform_version": gh.HARVESTER_VERSION, "revision_pinned_preview": True,
            "revision_pinned_bulk": True, "staging_sha256": gh._file_sha256(staging_path),
            "written_at": "2026-12-19T00:00:00+00:00",
        }

    def craft_source(root: Path, *, leak: bool = False, unclaimed: bool = False,
                     flipped: bool = False, empty_eval: bool = False, orphan: bool = False,
                     second_cat: bool = False) -> dict:
        root.mkdir(parents=True, exist_ok=True)
        out = root / "out"
        db_path = root / "state.db"
        cfg_path = root / "categories.yaml"
        cats = ["pyprobe"] + (["mathprobe"] if second_cat else [])
        write_source_config(cfg_path, out, db_path, cats)
        shared = "def shared_probe():\n    return 7\n"
        per_cat: dict[str, list] = {
            "pyprobe": [
                {"ds": "org/alpha", "rev": "rev-alpha", "license": "mit",
                 "train": [("a1", None), ("a2", None)] + ([("ashared", shared)] if leak else [])
                          + ([("anocode", None)] if orphan else []) + ([("aempty", None)] if empty_eval else []),
                 "eval": [] if empty_eval else ([("ashared", shared)] if leak else [("a3", None)])},
                {"ds": "org/beta", "rev": "rev-beta", "license": "mit",
                 "train": [("b1", None)],
                 "eval": [] if empty_eval else [("b2", None), ("b3", None)]},
                {"ds": "org/three", "rev": "rev-three", "license": "mit",
                 "train": [("c1", None)], "eval": [("c2", None)]},
            ]
        }
        if second_cat:
            per_cat["mathprobe"] = [
                {"ds": "org/gamma", "rev": "rev-gamma", "license": "mit",
                 "train": [("g1", None)], "eval": [("g2", None)]},
            ]
        db = gh.HarvesterStateDB(str(db_path))
        try:
            for cat, entries in per_cat.items():
                cat_dir = out / cat
                cat_dir.mkdir(parents=True, exist_ok=True)
                (cat_dir / "staging").mkdir(parents=True, exist_ok=True)
                train_rows, eval_rows = [], []
                for e in entries:
                    tagged_t = [(tag, rec(e["ds"], e["rev"], tag, code, include_code=(tag != "anocode")))
                                for tag, code in e["train"]]
                    tagged_e = [(tag, rec(e["ds"], e["rev"], tag, code)) for tag, code in e["eval"]]
                    staged = [r for _, r in tagged_t + tagged_e]
                    spath = gh._corpus_staging_path(cat_dir, e["ds"], e["rev"])
                    gh._atomic_write_jsonl(spath, staged)
                    gh._atomic_write_json(gh._provenance_path(cat_dir, e["ds"], e["rev"]),
                                          sidecar(e["ds"], e["rev"], len(staged), spath))
                    db.record_result(e["ds"], cat, "downloads", e["rev"], "2026-01-01", "HARVESTED",
                                     records_saved=len(staged), schema_map={"split": "train"},
                                     license=e["license"])
                    train_rows += [r for _, r in tagged_t]
                    eval_rows += [r for _, r in tagged_e]
                    for split_name, tagged in (("train", tagged_t), ("eval", tagged_e)):
                        for tag, r in tagged:
                            csha = gh._record_content_sha(r)
                            if csha is None:
                                continue
                            if unclaimed and tag == "b2":
                                continue
                            claimed = split_name
                            if flipped and tag == "b2":
                                claimed = "train" if split_name == "eval" else "eval"
                            db.claim_content(csha, claimed, r["source_dataset"], cat)
                gh._atomic_write_jsonl(cat_dir / "train.jsonl", train_rows)
                gh._atomic_write_jsonl(cat_dir / "eval.jsonl", eval_rows)
        finally:
            db.close()
        contributors = []
        for cat, entries in per_cat.items():
            for e in entries:
                if empty_eval and cat == "pyprobe":
                    rows = len(e["train"])
                else:
                    rows = len(e["train"]) + len(e["eval"])
                contributors.append({"dataset_id": e["ds"], "category": cat,
                                     "revision": e["rev"], "rows": rows})
        return {"root": root, "cfg": cfg_path, "out": out, "db": db_path,
                "cats": cats, "contributors": contributors}

    def write_spec(path: Path, *, pkg: Path, cats: list[str], approved: list[dict],
                   build: bool = True, source_config: Path | None = None,
                   scope: str = "private-internal", report_path: Path | None = None,
                   expected_view_hashes: dict | None = None,
                   expected_manifest_sha256: str | None = None,
                   extra: dict | None = None, omit: str | None = None) -> Path:
        doc: dict = {
            "schema_version": 1, "destination_scope": scope, "categories": list(cats),
            "approved_contributors": [dict(c) for c in approved], "package_dir": str(pkg),
        }
        if build:
            doc["source_config"] = str(source_config)
        if report_path is not None:
            doc["report_path"] = str(report_path)
        if expected_view_hashes is not None:
            doc["expected_view_hashes"] = expected_view_hashes
        if expected_manifest_sha256 is not None:
            doc["expected_manifest_sha256"] = expected_manifest_sha256
        if extra:
            doc.update(extra)
        if omit:
            doc.pop(omit, None)
        path.write_text(json.dumps(doc, indent=2) + "\n", encoding="utf-8", newline="\n")
        return path

    def receipt_at(path: Path) -> dict:
        return json.loads(path.read_text(encoding="utf-8"))

    def bounded_value_error(fn) -> str | None:
        try:
            fn()
            return None
        except ValueError as exc:
            msg = str(exc)
            if "\n" in msg or "\r" in msg or len(msg) >= 500:
                return "UNBOUNDED: " + msg[:200]
            return msg
        except Exception as exc:  # noqa: BLE001
            return f"WRONG_EXC {type(exc).__name__}: {exc}"

    with tempfile.TemporaryDirectory() as td:
        root = Path(td)
        no_cfg_cwd = root / "cwd_without_config"
        no_cfg_cwd.mkdir()

        # ------------------------------------------ build happy path (subprocess)
        src = craft_source(root / "src")
        approved = [c for c in src["contributors"] if c["dataset_id"] in ("org/alpha", "org/two", "org/beta")][:2]
        approved = [{"dataset_id": "org/alpha", "category": "pyprobe", "revision": "rev-alpha", "rows": 3},
                    {"dataset_id": "org/beta", "category": "pyprobe", "revision": "rev-beta", "rows": 3}]
        pkg = root / "pkg"
        spec_path = write_spec(root / "spec_build.json", pkg=pkg, cats=["pyprobe"],
                               approved=approved, build=True, source_config=src["cfg"])
        src_snap = snapshot_tree(src["root"])
        cp = subprocess.run([sys.executable, str(REPO / "gemma_dataset_harvester.py"),
                             "--release-build", str(spec_path)],
                            cwd=str(no_cfg_cwd), capture_output=True, text=True, timeout=120)
        check("E1/E3: --release-build subprocess exits 0 from a cwd with no categories.yaml",
              cp.returncode == 0, f"rc={cp.returncode} err={cp.stderr[-160:]}")
        check("E3: source candidate untouched by build (all file bytes identical, lock released)",
              snapshot_tree(src["root"]) == src_snap and not Path(str(src["db"]) + ".lock").exists())
        report_path = Path(str(pkg) + ".release_gate_report.json")
        if pkg.exists():
            receipt = receipt_at(report_path) if report_path.is_file() else {}
            check("E5: default report is the sibling <package_dir>.release_gate_report.json",
                  report_path.is_file() and not (pkg / "release_gate_report.json").exists())
            check("E5: receipt has exact 16-key shape; passed/0/[]; private-internal; version",
                  list(receipt) == RECEIPT_KEYS and receipt["schema_version"] == 1
                  and receipt["mode"] == "release-gate" and isinstance(receipt["generated_at"], str)
                  and receipt["harvester_version"] == "0.10.0-exec1c"
                  and receipt["package_dir"] == str(pkg)
                  and receipt["destination_scope"] == "private-internal"
                  and receipt["status"] == "passed" and receipt["exit_code"] == 0
                  and receipt["categories"] == ["pyprobe"] and receipt["approved_contributors"] == 2
                  and receipt["issues"] == [], json.dumps(receipt)[:200])
            # package layout
            expected_files = {
                "release_config.yaml", "harvester_state.db", "release_package_manifest.json",
                "harvested_datasets/pyprobe/train.jsonl", "harvested_datasets/pyprobe/eval.jsonl",
            }
            pkg_files = set(snapshot_tree(pkg))
            staging_files = sorted(p for p in pkg_files if "/staging/" in p)
            check("E3: package layout exact (config, DB, manifest, filtered views, approved staging/provenance only)",
                  expected_files <= pkg_files and len(staging_files) == 4
                  and all(("alpha" in p or "beta" in p) for p in staging_files)
                  and not any("three" in p or "mathprobe" in p or "gamma" in p for p in pkg_files),
                  f"files={sorted(pkg_files)}")
            def view_rows(cat: str, view: str) -> list[dict]:
                p = pkg / "harvested_datasets" / cat / view
                return [json.loads(ln) for ln in p.read_text(encoding="utf-8").splitlines() if ln.strip()]
            train_rows, eval_rows = view_rows("pyprobe", "train.jsonl"), view_rows("pyprobe", "eval.jsonl")
            check("E3: build filtered views to approved contributors only (no org/three rows)",
                  len(train_rows) == 3 and len(eval_rows) == 3
                  and {r["source_dataset"] for r in train_rows} == {"org/alpha", "org/beta"}
                  and {r["source_dataset"] for r in eval_rows} == {"org/alpha", "org/beta"}
                  and all(r.get("source_dataset") != "org/three" for r in train_rows + eval_rows))
            # staging/provenance byte-exact for approved
            exact_ok = True
            for ds, rev in (("org/alpha", "rev-alpha"), ("org/beta", "rev-beta")):
                for fn in (gh._corpus_staging_path, gh._provenance_path):
                    sfile = fn(src["out"] / "pyprobe", ds, rev)
                    dfile = pkg / "harvested_datasets/pyprobe/staging" / sfile.name
                    if not dfile.is_file() or dfile.read_bytes() != sfile.read_bytes():
                        exact_ok = False
            check("E3: approved staging + provenance copied byte-exact; unapproved not copied", exact_ok)
            # DB backup + config
            con = sqlite3.connect(str(pkg / "harvester_state.db"))
            try:
                integrity = con.execute("PRAGMA integrity_check").fetchone()[0]
                state_rows = con.execute("SELECT COUNT(*) FROM harvested_datasets").fetchone()[0]
            finally:
                con.close()
            check("E3: package state DB is a consistent backup (integrity ok; rows present)",
                  str(integrity).lower() == "ok" and state_rows == 3, f"integrity={integrity} rows={state_rows}")
            cfg_obj = yaml.safe_load((pkg / "release_config.yaml").read_text(encoding="utf-8"))
            gh.validate_config(cfg_obj)
            check("E3: release_config validates, package-absolute paths, categories=spec, api_key redacted",
                  Path(cfg_obj["harvester"]["state_db"]).resolve() == (pkg / "harvester_state.db").resolve()
                  and Path(cfg_obj["harvester"]["output_dir"]).resolve() == (pkg / "harvested_datasets").resolve()
                  and list(cfg_obj["categories"]) == ["pyprobe"]
                  and cfg_obj["harvester"]["local_llm"]["api_key"] == ""
                  and cfg_obj["harvester"]["local_llm"]["model"] == "probe-model"
                  and cfg_obj["harvester"]["local_llm"]["base_url"] == "http://127.0.0.1:1/v1")
            secret_hits = [rel for rel, data in snapshot_tree(pkg).items() if SECRET.encode() in data]
            check("E3: harvest secret absent from every file in the frozen package (redacted)", not secret_hits,
                  str(secret_hits))
            # manifest exact
            manifest = json.loads((pkg / "release_package_manifest.json").read_text(encoding="utf-8"))
            listed = {f["path"]: f for f in manifest["files"]}
            actual = snapshot_tree(pkg)
            manifest_ok = (
                manifest["schema_version"] == 1 and manifest["harvester_version"] == "0.10.0-exec1c"
                and manifest["destination_scope"] == "private-internal" and manifest["categories"] == ["pyprobe"]
                and set(listed) == set(actual) - {"release_package_manifest.json"}
                and all(listed[p]["sha256"] == sha256_bytes(actual[p]) and listed[p]["bytes"] == len(actual[p])
                        for p in listed)
                and list(manifest["files"]) == sorted(manifest["files"], key=lambda e: e["path"])
                and manifest["views"]["pyprobe"]["train.jsonl"]["rows"] == 3
                and manifest["views"]["pyprobe"]["eval.jsonl"]["rows"] == 3
                and manifest["views"]["pyprobe"]["train.jsonl"]["sha256"] == sha256_file(
                    pkg / "harvested_datasets/pyprobe/train.jsonl")
                and manifest["contributors"] == [
                    {"dataset_id": "org/alpha", "category": "pyprobe", "revision": "rev-alpha",
                     "rows": 3, "views": ["eval.jsonl", "train.jsonl"]},
                    {"dataset_id": "org/beta", "category": "pyprobe", "revision": "rev-beta",
                     "rows": 3, "views": ["eval.jsonl", "train.jsonl"]},
                ])
            check("E3: release_package_manifest exact (fields, view hashes, contributors, sorted file list)", manifest_ok)
            check("E3: no temp staging leftovers beside package", not list(root.glob(".release-build-*")))
            # receipt sub-blocks
            check("E4: receipt sub-blocks accurate (views/manifest/reconciliation/export_gate/split_integrity)",
                  receipt["views"]["pyprobe"]["train.jsonl"]["rows"] == 3
                  and receipt["views"]["pyprobe"]["eval.jsonl"]["rows"] == 3
                  and receipt["manifest"]["verified"] is True
                  and receipt["manifest"]["files_checked"] == len(listed)
                  and receipt["manifest"]["files_missing"] == [] and receipt["manifest"]["files_extra"] == []
                  and receipt["manifest"]["hash_mismatches"] == []
                  and receipt["reconciliation"] == {
                      "actual_contributors": 2, "approved_contributors": 2,
                      "missing_contributors": [], "extra_contributors": [], "row_mismatches": []}
                  and receipt["export_gate"]["contributors_total"] == 2
                  and receipt["export_gate"]["contributors_blocked"] == 0
                  and receipt["export_gate"]["view_failures_total"] == 0
                  and receipt["export_gate"]["rows_considered"] == 6
                  and all(c["verdict"] == "ALLOWED" for c in receipt["export_gate"]["contributors"])
                  and receipt["split_integrity"]["ok"] is True
                  and receipt["split_integrity"]["overlap"] == 0
                  and receipt["split_integrity"]["orphan_rows"] == 0
                  and receipt["split_integrity"]["ownership_mismatches"] == 0,
                  json.dumps(receipt["split_integrity"]))
            # ------------------------------------------ gate happy path (subprocess)
            gate_spec_path = write_spec(root / "spec_gate_default.json", pkg=pkg, cats=["pyprobe"],
                                        approved=approved, build=False)
            before_gate = snapshot_tree(pkg)
            cp = subprocess.run([sys.executable, str(REPO / "gemma_dataset_harvester.py"),
                                 "--release-gate", str(gate_spec_path)],
                                cwd=str(no_cfg_cwd), capture_output=True, text=True, timeout=120)
            receipt2 = receipt_at(report_path)
            check("E4: --release-gate subprocess exits 0 (no config needed); receipt passed; package byte-identical",
                  cp.returncode == 0 and receipt2["status"] == "passed" and receipt2["exit_code"] == 0
                  and snapshot_tree(pkg) == before_gate, f"rc={cp.returncode} err={cp.stderr[-120:]}")
            g2 = receipt_at(report_path)
            r1 = dict(receipt)
            r2 = dict(g2)
            r1.pop("generated_at"); r2.pop("generated_at")
            check("E4/E5: gate is deterministic except generated_at", r1 == r2)
            # ------------------------------------------ build variants
            # custom report path + 2 categories + empty existing dir
            src2 = craft_source(root / "src2", second_cat=True)
            approved2 = [{"dataset_id": "org/alpha", "category": "pyprobe", "revision": "rev-alpha", "rows": 3},
                         {"dataset_id": "org/beta", "category": "pyprobe", "revision": "rev-beta", "rows": 3},
                         {"dataset_id": "org/gamma", "category": "mathprobe", "revision": "rev-gamma", "rows": 2}]
            pkg2 = root / "pkg2"
            pkg2.mkdir()
            custom_report = root / "reports" / "pkg2.json"
            spec2 = write_spec(root / "spec2.json", pkg=pkg2, cats=["pyprobe", "mathprobe"],
                               approved=approved2, source_config=src2["cfg"], report_path=custom_report)
            rc2 = gh.run(["--release-build", str(spec2)])
            check("E3: build into an empty existing package_dir, two categories, custom report_path",
                  rc2 == 0 and custom_report.is_file() and receipt_at(custom_report)["status"] == "passed"
                  and not Path(str(pkg2) + ".release_gate_report.json").exists()
                  and list((pkg2 / "harvested_datasets").iterdir()) and
                  {p.name for p in (pkg2 / "harvested_datasets").iterdir()} == {"pyprobe", "mathprobe"},
                  f"rc={rc2}")
            # pinned spec passes
            mh = sha256_file(pkg / "release_package_manifest.json")
            tv = sha256_file(pkg / "harvested_datasets/pyprobe/train.jsonl")
            ev = sha256_file(pkg / "harvested_datasets/pyprobe/eval.jsonl")
            pins_spec = write_spec(root / "spec_pins.json", pkg=pkg, cats=["pyprobe"], approved=approved,
                                   build=False, expected_view_hashes={"pyprobe": {"train.jsonl": tv, "eval.jsonl": ev}},
                                   expected_manifest_sha256=mh, report_path=root / "r_pins.json")
            rcp = gh.run(["--release-gate", str(pins_spec)])
            check("E4: gate passes with correct expected_view_hashes + expected_manifest_sha256 pins",
                  rcp == 0 and receipt_at(root / "r_pins.json")["status"] == "passed")

            # ------------------------------------------ build refusals
            def expect_build_value_error(name: str, mutate_spec: dict | None = None,
                                         *, target_pkg: Path | None = None, pre=None) -> None:
                tgt = target_pkg if target_pkg is not None else root / f"bad_{name}"
                spec_doc = write_spec(root / f"spec_bad_{name}.json", pkg=tgt, cats=["pyprobe"],
                                      approved=approved, source_config=src["cfg"])
                if mutate_spec:
                    doc = json.loads(spec_doc.read_text(encoding="utf-8"))
                    doc.update(mutate_spec)
                    spec_doc.write_text(json.dumps(doc), encoding="utf-8")
                if pre:
                    pre(tgt)
                before = snapshot_tree(tgt) if tgt.exists() and tgt.is_dir() else {}
                msg = bounded_value_error(lambda: gh.run(["--release-build", str(spec_doc)]))
                after_snap = snapshot_tree(tgt) if tgt.is_dir() else {}
                ok = msg is not None and "UNBOUNDED" not in msg and "WRONG_EXC" not in msg
                if tgt.is_dir() and before:
                    ok = ok and after_snap == before
                elif target_pkg is None:
                    ok = ok and not tgt.exists() and not Path(str(tgt) + ".release_gate_report.json").exists()
                check(f"E3 refuses: {name}", ok, (msg or "accepted")[:120])

            nonempty = root / "nonempty_pkg"
            nonempty.mkdir()
            (nonempty / "keep.txt").write_text("x", encoding="utf-8")
            expect_build_value_error("non-empty package_dir", target_pkg=nonempty)
            file_pkg = root / "file_pkg"
            file_pkg.write_text("file", encoding="utf-8")
            m = bounded_value_error(lambda: gh.run(["--release-build", str(write_spec(
                root / "spec_file_pkg.json", pkg=file_pkg, cats=["pyprobe"], approved=approved,
                source_config=src["cfg"]))]))
            check("E3 refuses: package_dir is an existing file", m is not None and "UNBOUNDED" not in m, (m or "accepted")[:100])
            # bad source config / missing DB / malformed source view / unknown category
            badsrc = root / "badsrc"
            badsrc.mkdir()
            (badsrc / "categories.yaml").write_text("harvester:\n  unknown: 1\n", encoding="utf-8")
            expect_build_value_error("invalid source config", target_pkg=root / "bad_pkg_cfg",
                                     mutate_spec={"source_config": str(badsrc / "categories.yaml")})
            src_missing_db = craft_source(root / "src_nodb")
            src_missing_db["db"].unlink()
            expect_build_value_error("missing source state DB", target_pkg=root / "bad_pkg_db",
                                     mutate_spec={"source_config": str(src_missing_db["cfg"])})
            src_mal = craft_source(root / "src_mal")
            (src_mal["out"] / "pyprobe" / "train.jsonl").write_text("{not json\n", encoding="utf-8")
            expect_build_value_error("malformed source view", target_pkg=root / "bad_pkg_mal",
                                     mutate_spec={"source_config": str(src_mal["cfg"])})
            expect_build_value_error("spec category not in source config", target_pkg=root / "bad_pkg_cat",
                                     mutate_spec={"categories": ["nope"],
                                                  "approved_contributors": [{"dataset_id": "org/alpha", "category": "nope",
                                                                             "revision": "rev-alpha", "rows": 3}]})
            # source lock held -> exit 2, nothing built
            lockp = Path(str(src["db"]) + ".lock")
            lockp.write_text(json.dumps({"pid": os.getpid(), "mode": "held"}), encoding="utf-8")
            pkg_locked = root / "pkg_locked"
            spec_locked = write_spec(root / "spec_locked.json", pkg=pkg_locked, cats=["pyprobe"],
                                     approved=approved, source_config=src["cfg"])
            rc_locked = gh.run(["--release-build", str(spec_locked)])
            lockp.unlink()
            check("E3: source run lock held -> RUN_EXIT_LOCKED (2), nothing built/reported",
                  rc_locked == gh.RUN_EXIT_LOCKED == 2 and not pkg_locked.exists()
                  and not Path(str(pkg_locked) + ".release_gate_report.json").exists(), f"rc={rc_locked}")

            # ------------------------------------------ spec validation matrix
            def expect_spec_error(name: str, lever: str, doc_mutator=None) -> None:
                pkg_none = root / f"never_{name.replace(' ', '_')}"
                base_doc = {
                    "schema_version": 1, "destination_scope": "private-internal",
                    "categories": ["pyprobe"],
                    "approved_contributors": [dict(c) for c in approved],
                    "package_dir": str(pkg_none),
                }
                if lever == "--release-build":
                    base_doc["source_config"] = str(src["cfg"])
                if doc_mutator:
                    doc_mutator(base_doc)
                sp = root / f"spec_err_{name.replace(' ', '_')}_{lever[-5:]}.json"
                sp.write_text(json.dumps(base_doc), encoding="utf-8")
                msg = bounded_value_error(lambda: gh.run([lever, str(sp)]))
                ok = msg is not None and "UNBOUNDED" not in msg and "WRONG_EXC" not in msg
                ok = ok and not pkg_none.exists() and not Path(str(pkg_none) + ".release_gate_report.json").exists()
                check(f"E2 {lever} rejects: {name}", ok, (msg or "accepted")[:110])

            for lever in ("--release-build", "--release-gate"):
                expect_spec_error("public destination scope", lever, lambda d: d.update(destination_scope="public"))
                expect_spec_error("unknown key", lever, lambda d: d.update(extra_key=1))
                expect_spec_error("missing destination_scope", lever, lambda d: d.pop("destination_scope"))
                expect_spec_error("schema_version true", lever, lambda d: d.update(schema_version=True))
                expect_spec_error("schema_version 1.0", lever, lambda d: d.update(schema_version=1.0))
                expect_spec_error("schema_version 2", lever, lambda d: d.update(schema_version=2))
                expect_spec_error("categories duplicate", lever, lambda d: d.update(categories=["pyprobe", "pyprobe"]))
                expect_spec_error("categories empty", lever, lambda d: d.update(categories=[]))
                expect_spec_error("contributors empty", lever, lambda d: d.update(approved_contributors=[]))
                expect_spec_error("contributor extra key", lever, lambda d: d["approved_contributors"][0].update(extra=1))
                expect_spec_error("contributor rows 0", lever, lambda d: d["approved_contributors"][0].update(rows=0))
                expect_spec_error("contributor rows true", lever, lambda d: d["approved_contributors"][0].update(rows=True))
                expect_spec_error("contributor rows float", lever, lambda d: d["approved_contributors"][0].update(rows=1.0))
                expect_spec_error("contributor duplicate", lever, lambda d: d["approved_contributors"].append(dict(d["approved_contributors"][0])))
                expect_spec_error("contributor category outside", lever, lambda d: d["approved_contributors"][0].update(category="nope"))
                expect_spec_error("expected_view_hashes bad hex", lever,
                                  lambda d: d.update(expected_view_hashes={"pyprobe": {"train.jsonl": "ABC"}}))
                expect_spec_error("expected_manifest_sha256 bad", lever, lambda d: d.update(expected_manifest_sha256="xyz"))
                expect_spec_error("report_path inside package", lever,
                                  lambda d: d.update(report_path=str(Path(d["package_dir"]) / "report.json")))
            # source_config asymmetry
            sp_gate_src = root / "spec_gate_src.json"
            sp_gate_src.write_text(json.dumps({
                "schema_version": 1, "destination_scope": "private-internal", "categories": ["pyprobe"],
                "approved_contributors": approved, "package_dir": str(pkg), "source_config": str(src["cfg"]),
            }), encoding="utf-8")
            msg = bounded_value_error(lambda: gh.run(["--release-gate", str(sp_gate_src)]))
            check("E2: gate rejects source_config key", msg is not None and "source_config" in msg, (msg or "accepted")[:100])
            sp_build_nosrc = root / "spec_build_nosrc.json"
            sp_build_nosrc.write_text(json.dumps({
                "schema_version": 1, "destination_scope": "private-internal", "categories": ["pyprobe"],
                "approved_contributors": approved, "package_dir": str(root / "never_nosrc"),
            }), encoding="utf-8")
            msg = bounded_value_error(lambda: gh.run(["--release-build", str(sp_build_nosrc)]))
            check("E2: build requires source_config", msg is not None and "source_config" in msg
                  and not (root / "never_nosrc").exists(), (msg or "accepted")[:100])
            for label, raw in (("missing spec file", None), ("invalid JSON", "{bad"), ("non-object JSON", "[]")):
                sp = root / f"spec_{label.replace(' ', '_')}.json"
                if raw is not None:
                    sp.write_text(raw, encoding="utf-8")
                msg = bounded_value_error(lambda sp=sp: gh.run(["--release-gate", str(sp)]))
                check(f"E2 rejects: {label}", msg is not None and "UNBOUNDED" not in msg, (msg or "accepted")[:90])

            # ------------------------------------------ lever guard refusals
            gate_spec = write_spec(root / "spec_guard.json", pkg=pkg, cats=["pyprobe"], approved=approved,
                                   build=False, report_path=root / "guard_report.json")
            combos = [
                ("both release levers", ["--release-gate", str(gate_spec), "--release-build", str(gate_spec)]),
                ("release + export-check", ["--release-gate", str(gate_spec), "--export-check"]),
                ("release + category modifier", ["--release-gate", str(gate_spec), "--category", "pyprobe"]),
                ("release + harvest knob workers", ["--release-gate", str(gate_spec), "--workers", "2"]),
                ("release + decision modifier", ["--release-gate", str(gate_spec), "--decision", "allow"]),
            ]
            for label, argv in combos:
                msg = bounded_value_error(lambda argv=argv: gh.run(argv))
                check(f"E1 lever guard refuses pre-work: {label}",
                      msg is not None and "UNBOUNDED" not in msg
                      and not (root / "guard_report.json").exists(), (msg or "accepted")[:100])

            # ------------------------------------------ blocked matrix on pkg (mutate + restore)
            pkg_snapshot = snapshot_tree(pkg)
            base_manifest = json.loads(pkg_snapshot["release_package_manifest.json"].decode("utf-8"))

            def gate_case(name: str, mutate, expect_issue: str, *, spec_overrides: dict | None = None,
                          extra_assert=None) -> None:
                restore_tree(pkg, pkg_snapshot)
                mutate(pkg)
                rp = root / f"rep_{name.replace(' ', '_')}.json"
                approved_use = [dict(c) for c in approved]
                cats_use = ["pyprobe"]
                evh = None
                ems = None
                if spec_overrides:
                    approved_use = spec_overrides.get("approved", approved_use)
                    cats_use = spec_overrides.get("categories", cats_use)
                    evh = spec_overrides.get("expected_view_hashes")
                    ems = spec_overrides.get("expected_manifest_sha256")
                sp = write_spec(root / f"spec_c_{name.replace(' ', '_')}.json", pkg=pkg, cats=cats_use,
                                approved=approved_use, build=False, report_path=rp,
                                expected_view_hashes=evh, expected_manifest_sha256=ems)
                rc = gh.run(["--release-gate", str(sp)])
                rec = receipt_at(rp) if rp.is_file() else {}
                issues = rec.get("issues", [])
                ok = (rc == gh.RUN_EXIT_EXPORT_BLOCKED == 3 and rec.get("status") == "blocked"
                      and rec.get("exit_code") == 3 and issues == sorted(set(issues))
                      and any(i.startswith(expect_issue) for i in issues))
                if extra_assert:
                    ok = ok and bool(extra_assert(rec))
                check(f"E4 blocked: {name} -> exit 3, {expect_issue}", ok,
                      f"rc={rc} issues={issues[:3]}")
                restore_tree(pkg, pkg_snapshot)

            def rewrite_manifest(mut) -> None:
                m = json.loads(pkg_snapshot["release_package_manifest.json"].decode("utf-8"))
                mut(m)
                (pkg / "release_package_manifest.json").write_text(json.dumps(m, indent=2) + "\n", encoding="utf-8")

            def m_tamper_config(p: Path) -> None:
                c = yaml.safe_load((p / "release_config.yaml").read_text(encoding="utf-8"))
                c["harvester"]["local_llm"]["api_key"] = "tampered-secret"
                (p / "release_config.yaml").write_text(yaml.safe_dump(c, sort_keys=False), encoding="utf-8", newline="\n")

            def m_append_view_ws(p: Path) -> None:
                (p / "harvested_datasets/pyprobe/train.jsonl").write_bytes(
                    (p / "harvested_datasets/pyprobe/train.jsonl").read_bytes() + b" ")

            def m_corrupt_view(p: Path) -> None:
                (p / "harvested_datasets/pyprobe/eval.jsonl").write_text("{bad\n", encoding="utf-8")

            def m_extra_file(p: Path) -> None:
                (p / "extra.txt").write_text("extra", encoding="utf-8")

            def m_remove_sidecar(p: Path) -> None:
                sidecars = sorted((p / "harvested_datasets/pyprobe/staging").glob("*.provenance.json"))
                sidecars[0].unlink()

            def m_manifest_file_hash(p: Path) -> None:
                rewrite_manifest(lambda m: m["files"][0].update(sha256="0" * 64))

            def m_manifest_public(p: Path) -> None:
                rewrite_manifest(lambda m: m.update(destination_scope="public"))

            def m_manifest_cats(p: Path) -> None:
                rewrite_manifest(lambda m: m.update(categories=["other"]))

            def m_db_license(p: Path) -> None:
                dbp = p / "harvester_state.db"
                con = sqlite3.connect(str(dbp))
                try:
                    con.execute("UPDATE harvested_datasets SET license='gpl-3.0' WHERE dataset_id='org/beta'")
                    con.commit()
                finally:
                    con.close()
                raw = dbp.read_bytes()
                rewrite_manifest(lambda m: [f.update(sha256=sha256_bytes(raw), bytes=len(raw))
                                            for f in m["files"] if f["path"] == "harvester_state.db"])

            gate_case("tampered release_config", m_tamper_config, "HASH_MISMATCH",
                      extra_assert=lambda r: any("release_config.yaml" in i for i in r["issues"]))
            gate_case("changed view bytes", m_append_view_ws, "HASH_MISMATCH")
            gate_case("corrupt view line", m_corrupt_view, "VIEW_FAILURE")
            gate_case("extra package file", m_extra_file, "EXTRA_FILE")
            gate_case("missing listed file", m_remove_sidecar, "MISSING_FILE")
            gate_case("manifest file hash pin tampered", m_manifest_file_hash, "HASH_MISMATCH")
            gate_case("manifest public destination scope", m_manifest_public, "DESTINATION_SCOPE")
            gate_case("manifest categories mismatch", m_manifest_cats, "MANIFEST_MISMATCH")
            gate_case("expected_view_hashes wrong pin", lambda p: None, "EXPECTED_VIEW_HASH_MISMATCH",
                      spec_overrides={"expected_view_hashes": {"pyprobe": {"train.jsonl": "0" * 64, "eval.jsonl": "0" * 64}}})
            gate_case("expected_manifest_sha256 wrong pin", lambda p: None, "EXPECTED_MANIFEST_MISMATCH",
                      spec_overrides={"expected_manifest_sha256": "0" * 64})
            gate_case("approved ledger extra missing contributor", lambda p: None, "MISSING_CONTRIBUTOR",
                      spec_overrides={"approved": approved + [{"dataset_id": "org/three", "category": "pyprobe",
                                                               "revision": "rev-three", "rows": 2}]})
            gate_case("approved ledger rows mismatch", lambda p: None, "ROW_MISMATCH",
                      spec_overrides={"approved": [dict(approved[0], rows=99), approved[1]]})
            gate_case("approved ledger missing contributor (extra in package)", lambda p: None, "EXTRA_CONTRIBUTOR",
                      spec_overrides={"approved": [approved[0]]})
            gate_case("approved ledger wrong revision", lambda p: None, "MISSING_CONTRIBUTOR",
                      spec_overrides={"approved": [dict(approved[0], revision="rev-wrong"), approved[1]]})
            gate_case("unresolved policy license (export gate blocked)", m_db_license, "EXPORT_GATE_BLOCKED",
                      extra_assert=lambda r: r["export_gate"]["contributors_blocked"] >= 1
                      and any(c["verdict"] != "ALLOWED" for c in r["export_gate"]["contributors"]))
            restore_tree(pkg, pkg_snapshot)
            check("E4: package restored byte-identical after blocked-matrix runs",
                  snapshot_tree(pkg) == pkg_snapshot)

            # ------------------------------------------ source variants -> blocked builds
            def build_variant(name: str, src_info: dict, approved_list: list[dict], expect_issue: str,
                              cats: list[str] | None = None) -> None:
                vpkg = root / f"pkgv_{name}"
                sp = write_spec(root / f"specv_{name}.json", pkg=vpkg, cats=cats or ["pyprobe"],
                                approved=approved_list, source_config=src_info["cfg"])
                rc = gh.run(["--release-build", str(sp)])
                rp = Path(str(vpkg) + ".release_gate_report.json")
                rec = receipt_at(rp) if rp.is_file() else {}
                ok = (rc == gh.RUN_EXIT_EXPORT_BLOCKED == 3 and rec.get("status") == "blocked"
                      and any(i.startswith(expect_issue) for i in rec.get("issues", [])))
                check(f"E4 build+gate blocked: {name} -> exit 3, {expect_issue}", ok,
                      f"rc={rc} issues={rec.get('issues', [])[:3]}")

            def appr(src_info: dict, ds_list: list[str], *, rows_override: dict | None = None) -> list[dict]:
                out = []
                for c in src_info["contributors"]:
                    if c["dataset_id"] in ds_list and c["category"] == "pyprobe":
                        item = {k: c[k] for k in ("dataset_id", "category", "revision", "rows")}
                        if rows_override and c["dataset_id"] in rows_override:
                            item["rows"] = rows_override[c["dataset_id"]]
                        out.append(item)
                return out

            leak_src = craft_source(root / "src_leak", leak=True)
            build_variant("split leak", leak_src, appr(leak_src, ["org/alpha", "org/beta"]), "SPLIT_LEAK")
            rec_leak = receipt_at(Path(str(root / "pkgv_split leak") + ".release_gate_report.json"))
            check("E4: split-leak receipt reports overlap >= 1 and split_integrity.ok false",
                  rec_leak.get("split_integrity", {}).get("overlap", 0) >= 1
                  and rec_leak.get("split_integrity", {}).get("ok") is False)
            unclaimed_src = craft_source(root / "src_unclaimed", unclaimed=True)
            build_variant("split ownership missing", unclaimed_src, appr(unclaimed_src, ["org/alpha", "org/beta"]),
                          "SPLIT_OWNERSHIP")
            flipped_src = craft_source(root / "src_flipped", flipped=True)
            build_variant("split ownership mismatch", flipped_src, appr(flipped_src, ["org/alpha", "org/beta"]),
                          "SPLIT_OWNERSHIP")
            empty_src = craft_source(root / "src_empty", empty_eval=True)
            build_variant("empty eval view", empty_src, appr(empty_src, ["org/alpha", "org/beta"]), "EMPTY_VIEW")
            orphan_src = craft_source(root / "src_orphan", orphan=True)
            build_variant("orphan row without content hash", orphan_src, appr(orphan_src, ["org/alpha", "org/beta"]),
                          "SPLIT_OWNERSHIP")
            rec_orphan = receipt_at(Path(str(root / "pkgv_orphan row without content hash") + ".release_gate_report.json"))
            check("E4: orphan-row receipt reports orphan_rows >= 1", rec_orphan.get("split_integrity", {}).get("orphan_rows", 0) >= 1,
                  json.dumps(rec_orphan.get("split_integrity")))
            build_variant("approved ledger missing contributor", src,
                          [approved[0], {"dataset_id": "org/delta", "category": "pyprobe",
                                         "revision": "rev-delta", "rows": 1}], "MISSING_CONTRIBUTOR")
            build_variant("approved ledger rows mismatch", src, [dict(approved[0], rows=9), approved[1]], "ROW_MISMATCH")

            # ------------------------------------------ gate precondition refusals + relocation
            def expect_gate_precond(name: str, prep) -> None:
                tgt = root / f"pre_{name.replace(' ', '_')}"
                shutil.copytree(pkg, tgt)
                prep(tgt)
                rp = root / f"rep_pre_{name.replace(' ', '_')}.json"
                sp = write_spec(root / f"spec_pre_{name.replace(' ', '_')}.json", pkg=tgt, cats=["pyprobe"],
                                approved=approved, build=False, report_path=rp)
                msg = bounded_value_error(lambda: gh.run(["--release-gate", str(sp)]))
                check(f"E4 rejects precondition: {name} -> bounded ValueError, nothing written",
                      msg is not None and "UNBOUNDED" not in msg and "WRONG_EXC" not in msg and not rp.exists(),
                      (msg or "accepted")[:100])

            expect_gate_precond("missing package_dir", lambda t: shutil.rmtree(t))
            expect_gate_precond("missing release_config.yaml", lambda t: (t / "release_config.yaml").unlink())
            expect_gate_precond("invalid release_config.yaml",
                                lambda t: (t / "release_config.yaml").write_text("harvester:\n  x: 1\n", encoding="utf-8"))
            expect_gate_precond("missing manifest", lambda t: (t / "release_package_manifest.json").unlink())
            expect_gate_precond("invalid manifest JSON",
                                lambda t: (t / "release_package_manifest.json").write_text("{bad", encoding="utf-8"))
            expect_gate_precond("missing state DB", lambda t: (t / "harvester_state.db").unlink())
            # relocated package -> blocked receipt (CONFIG_PATH_MISMATCH) not silently passed
            relo = root / "relocated_pkg"
            shutil.copytree(pkg, relo)
            rel_spec = write_spec(root / "spec_relo.json", pkg=relo, cats=["pyprobe"], approved=approved,
                                  build=False, report_path=root / "rep_relo.json")
            rc_relo = gh.run(["--release-gate", str(rel_spec)])
            rel_rec = receipt_at(root / "rep_relo.json") if (root / "rep_relo.json").is_file() else {}
            check("E4: relocated package (absolute release_config paths) blocked with CONFIG_PATH_MISMATCH",
                  rc_relo == 3 and rel_rec.get("status") == "blocked"
                  and any(i.startswith("CONFIG_PATH_MISMATCH") for i in rel_rec.get("issues", [])),
                  f"rc={rc_relo} issues={rel_rec.get('issues', [])[:2]}")

            # ------------------------------------------ mutants on copies
            MUTANTS = [
                ("(a) public destination scope accepted", "gemma_dataset_harvester.py",
                 '    if raw.get("destination_scope") != RELEASE_DESTINATION_SCOPE:\n'
                 '        raise ValueError(\'spec.destination_scope: must be exactly "private-internal"\')',
                 '    if False:\n'
                 '        raise ValueError(\'spec.destination_scope: must be exactly "private-internal"\')',
                 "test_spec_destination_scope_public_refused"),
                ("(b) nonempty-view check skipped", "gemma_dataset_harvester.py",
                 '            if not entry["exists"] or entry["rows"] <= 0:\n'
                 '                issues.append(f"EMPTY_VIEW: {cat}/{view_name} has no rows")',
                 '            if False:\n'
                 '                issues.append(f"EMPTY_VIEW: {cat}/{view_name} has no rows")',
                 "test_gate_blocks_empty_view"),
                ("(c) split-leak check skipped", "gemma_dataset_harvester.py",
                 '    if overlap:\n        issues.append(\n            f"SPLIT_LEAK: {len(overlap)} content hash(es) appear in both"\n            " train and eval views"\n        )',
                 '    if False:\n        issues.append(\n            f"SPLIT_LEAK: {len(overlap)} content hash(es) appear in both"\n            " train and eval views"\n        )',
                 "test_gate_blocks_split_leak"),
                ("(d) approved-ledger reconciliation skipped", "gemma_dataset_harvester.py",
                 "    missing = sorted(k for k in approved_map if k not in actual_map)\n"
                 "    extra = sorted(k for k in actual_map if k not in approved_map)",
                 "    missing = []\n    extra = []",
                 "test_gate_blocks_extra_contributor"),
                ("(e) manifest sha256 verification skipped", "gemma_dataset_harvester.py",
                 '            if (_file_sha256(p) != entry["sha256"]) or (\n'
                 '                p.stat().st_size != entry["bytes"]\n'
                 '            ):\n'
                 '                hash_mismatches.append(rel)',
                 '            if False:\n'
                 '                hash_mismatches.append(rel)',
                 "test_gate_blocks_tampered_release_config"),
                ("(f) build copies unfiltered views", "gemma_dataset_harvester.py",
                 "                    if key in approved_keys:",
                 "                    if True:",
                 "test_build_filters_unapproved_rows"),
            ]

            def copy_suite(dest: Path) -> None:
                dest.mkdir(parents=True, exist_ok=True)
                shutil.copy2(REPO / "gemma_dataset_harvester.py", dest / "gemma_dataset_harvester.py")
                shutil.copytree(REPO / "tests", dest / "tests")
                # keep the copy small: only conftest + the target test file matter
                for extra in list((dest / "tests").iterdir()):
                    if extra.name not in ("conftest.py", "test_release_gate.py"):
                        if extra.is_dir():
                            shutil.rmtree(extra)
                        else:
                            extra.unlink()

            def run_selector(cwd: Path, selector: str) -> tuple[int, str]:
                pr = run([sys.executable, "-m", "pytest", "tests/test_release_gate.py", "-q", "-k", selector], cwd=cwd)
                return pr.returncode, (pr.stdout + pr.stderr)

            with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as mtd:
                control = Path(mtd) / "control"
                copy_suite(control)
                control_codes = [run_selector(control, sel)[0] for *_, sel in MUTANTS]
                check("mutants: pristine control passes all six kill tests", all(rc == 0 for rc in control_codes),
                      f"exit codes={control_codes}")
                for label, rel, old, new, selector in MUTANTS:
                    dest = Path(mtd) / label.split()[0].strip("()")
                    copy_suite(dest)
                    target = dest / rel
                    src_text = target.read_text(encoding="utf-8")
                    if old not in src_text:
                        check(f"mutant {label} killed", False, "anchor not found")
                        continue
                    target.write_text(src_text.replace(old, new, 1), encoding="utf-8")
                    pc = run([sys.executable, "-m", "py_compile", str(target)], cwd=dest)
                    if pc.returncode != 0:
                        check(f"mutant {label} killed", False, "mutation produced SyntaxError (probe defect)")
                        continue
                    rc, out = run_selector(dest, selector)
                    check(f"mutant {label} killed", rc == 1 and "failed" in out.lower(),
                          f"rc={rc} selector={selector}")

    failed = [name for name, ok, _ in RESULTS if not ok]
    print(f"\nSUMMARY: {len(RESULTS) - len(failed)} passed, {len(failed)} failed")
    if failed:
        print("FAILED CHECKS: " + "; ".join(failed))
    return 1 if failed else 0


if __name__ == "__main__":
    raise SystemExit(main())
