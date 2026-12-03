"""QA/QC adversarial probe for the iter3 remediation (commit 5615525) vs
audit qa_qc/reports/P0P1-2026-12-02_iter2_audit.md (REJECT F1/F2).

Exercises, through the CLI boundary (--export-check) or the harvest
entry points, the audit-exact reproductions plus bypass variants the
committed tests do not name individually:

F1: NaN in an EXTRA field of an otherwise-valid record (the audit's own
    repro), nested NaN, NaN as a STRING (must stay valid), 1e999
    (RFC-8259-grammar-legal, must stay valid), -Infinity in eval.jsonl,
    CRLF line numbering, parser-limit in eval.jsonl replacing a prior
    successful report.
F2: torn state schema_json, records_staged=0 against retained staging,
    deleted staging against records_staged=1, correct-hash-but-unpinned
    sidecar, explicit-null vs "default"-string config, dup-only zero-yield
    retry (HARVESTED_DUP_ONLY) keeping original evidence, version-bump
    zero-yield withholding the old revision from the views, and the
    --revise binding refresh.

Prints "PROBE <name>: PASS/FAIL ..." lines; exit 0 iff every probe passes.
Run from the repo root: python qa_qc/reports/P0P1-2026-12-02_iter3_qa_probe.py
"""

import json
import shutil
import sys
import tempfile
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

import gemma_dataset_harvester as gh
from gemma_dataset_harvester import HarvesterStateDB, harvest_category

VALID_MAP = {
    "accept": True, "reason": "text", "header_col": None,
    "target_col": "content", "test_col": None, "is_raw_code_file": False,
}
gh.ask_gemma_schema_map = lambda **kw: dict(VALID_MAP)

RESULTS: List[Tuple[str, bool, str]] = []


def check(name: str, ok: bool, detail: str) -> None:
    RESULTS.append((name, ok, detail))
    print(f"PROBE {name}: {'PASS' if ok else 'FAIL'} {detail}", flush=True)


def record(ds_id: str, sha: str, tag: str, **extra: Any) -> Dict[str, Any]:
    rec = {
        "full_code": f"def fn_{tag}():\n    return {tag!r}\n",
        "source_dataset": ds_id, "sha": sha, "header": f"# {tag}",
    }
    rec.update(extra)
    return rec


def sidecar(ds_id: str, sha: str, **over: Any) -> Dict[str, Any]:
    payload = {
        "schema": gh.PROVENANCE_SCHEMA_VERSION,
        "dataset_id": ds_id, "revision": sha, "split": "train",
        "split_role": "train", "config": None,
        "source_row_locator": gh._SOURCE_ROW_LOCATOR,
        "rows_scanned": 1, "records_staged": 1, "quarantined_staged": 0,
        "scan_truncated": False, "transform_version": gh.HARVESTER_VERSION,
        "revision_pinned_preview": True, "revision_pinned_bulk": True,
        "written_at": "2026-12-02T00:00:00+00:00",
    }
    payload.update(over)
    return payload


def _extend_with_sourced_row(c: "Corpus", line: str, rec: Dict[str, Any]) -> None:
    """Append a view line plus its staged counterpart and re-bind the
    sidecar — a valid exported row must be a member of the staging the
    sidecar describes (iter3-audit F2a)."""
    path = c.cat_dir / "train.jsonl"
    path.write_text(path.read_text(encoding="utf-8") + line + "\n", encoding="utf-8")
    staged_path = gh._corpus_staging_path(c.cat_dir, "org/x", c.sha)
    staged = gh._read_jsonl(staged_path)
    staged.append(rec)
    gh._atomic_write_jsonl(staged_path, staged)
    sc_path = gh._provenance_path(c.cat_dir, "org/x", c.sha)
    sc = json.loads(sc_path.read_text(encoding="utf-8"))
    sc["records_staged"] = len(staged)
    sc["staging_sha256"] = gh._file_sha256(staged_path)
    gh._atomic_write_json(sc_path, sc)


class Corpus:
    """Minimal hand-built gate fixture: one org/x@sha1 contributor."""

    def __init__(self, root: Path, tag: str) -> None:
        self.out_root = root / f"gate-{tag}"
        self.cat = "python"
        self.cat_dir = self.out_root / self.cat
        (self.cat_dir / "staging").mkdir(parents=True)
        self.db_path = root / f"state-{tag}.db"
        self.db = HarvesterStateDB(str(self.db_path))
        self.sha = "sha1"
        self.rec = record("org/x", self.sha, "a")
        self.state_schema: Optional[Dict[str, Any]] = {"split": "train"}
        self.sidecar_payload: Optional[Dict[str, Any]] = sidecar("org/x", self.sha)

    def materialize(self) -> None:
        (self.cat_dir / "train.jsonl").write_text(
            json.dumps(self.rec) + "\n", encoding="utf-8")
        (self.cat_dir / "eval.jsonl").write_text("", encoding="utf-8")
        if self.sidecar_payload is not None:
            gh._atomic_write_jsonl(
                gh._corpus_staging_path(self.cat_dir, "org/x", self.sha), [self.rec])
            self.sidecar_payload["staging_sha256"] = gh._file_sha256(
                gh._corpus_staging_path(self.cat_dir, "org/x", self.sha))
            gh._atomic_write_json(
                gh._provenance_path(self.cat_dir, "org/x", self.sha),
                self.sidecar_payload)
        if self.state_schema is not None:
            self.db.record_result(
                "org/x", self.cat, "downloads", self.sha, "2026-01-01",
                "HARVESTED", records_saved=1, schema_map=self.state_schema,
                license="mit")

    def cfg(self) -> Path:
        p = self.out_root.parent / f"cfg_{self.out_root.name}.yaml"
        p.write_text(
            "harvester:\n  top_k: 5\n  max_samples_per_dataset: 50\n"
            "  eval_holdout_ratio: 0.1\n"
            f'  output_dir: "{self.out_root.as_posix()}"\n'
            f'  state_db: "{self.db_path.as_posix()}"\n'
            '  local_llm:\n    model: "m"\n'
            '    base_url: "http://127.0.0.1:1/v1"\n    api_key: "k"\n'
            "  license_allowlist:\n    - \"mit\"\n"
            "categories:\n  python:\n    search_query: \"python code\"\n"
            '    modality: "code"\n', encoding="utf-8")
        return p

    def export_check(self) -> Tuple[int, Dict[str, Any]]:
        rc = gh.run(["--config", str(self.cfg()), "--export-check"])
        report = json.loads(
            (self.out_root / "export_gate_report.json").read_text(encoding="utf-8"))
        return rc, report

    def failures(self, report: Dict[str, Any]) -> List[Dict[str, Any]]:
        return report["categories"][self.cat]["view_failures"]

    def entry(self, report: Dict[str, Any]) -> Dict[str, Any]:
        return report["categories"][self.cat]["contributors"][0]


def harvest_cfg(out_root: Path) -> Dict[str, Any]:
    return {
        "top_k": 5, "max_samples_per_dataset": 50, "eval_holdout_ratio": 0.25,
        "output_dir": str(out_root),
        "local_llm": {"model": "m", "base_url": "http://127.0.0.1:1/v1", "api_key": "k"},
    }


class _DS:
    def __init__(self, id: str, sha: str, lm: str) -> None:
        self.id, self.sha, self.last_modified = id, sha, lm
        self.gated, self.license, self.card_data = False, "mit", None


class _API:
    def __init__(self, items: List[_DS]) -> None:
        self.items = items

    def list_datasets(self, search=None, sort=None, limit=None, expand=None):
        return list(self.items)


# ------------------------------------------------------------- F1 probes

def f1_probes(root: Path) -> None:
    # 1. the audit's exact repro: NaN in an EXTRA field of a valid record
    c = Corpus(root, "f1-nan-extra"); c.materialize()
    p = c.cat_dir / "train.jsonl"
    p.write_text(p.read_text(encoding="utf-8")
                 + json.dumps(record("org/x", "sha1", "b", note=float("nan"))).replace(
                     '"note": NaN', '"note": NaN') + "\n", encoding="utf-8")
    # write the raw literal explicitly (json.dumps would emit NaN anyway)
    p.write_text(p.read_text(encoding="utf-8").splitlines()[0] + "\n"
                 + '{"full_code": "def b(): pass", "source_dataset": "org/x",'
                   ' "sha": "sha1", "note": NaN}\n', encoding="utf-8")
    rc, rep = c.export_check()
    check("f1-nan-in-extra-field-of-valid-record",
          rc == 3 and c.failures(rep) == [{"view": "train.jsonl", "line": 2,
                                           "reason": "NONSTANDARD_NUMBER"}]
          and c.entry(rep)["reason"] == "POLICY_RESOLVED",
          f"exit={rc} failures={c.failures(rep)}")

    # 2. nested NaN
    c = Corpus(root, "f1-nan-nested"); c.materialize()
    p = c.cat_dir / "train.jsonl"
    p.write_text(p.read_text(encoding="utf-8")
                 + '{"full_code": "x", "source_dataset": "org/x", "sha": "sha1",'
                   ' "a": {"b": [1, {"c": NaN}]}}\n', encoding="utf-8")
    rc, rep = c.export_check()
    check("f1-nested-nan", rc == 3 and c.failures(rep)[0]["reason"] == "NONSTANDARD_NUMBER"
          and c.failures(rep)[0]["line"] == 2, f"exit={rc} failures={c.failures(rep)}")

    # 3. NaN as a STRING stays valid (control; same contributor so no
    #    state-less second contributor appears)
    c = Corpus(root, "f1-nan-string"); c.materialize()
    _extend_with_sourced_row(
        c,
        '{"full_code": "x", "source_dataset": "org/x", "sha": "sha1",'
        ' "note": "NaN"}',
        {"full_code": "x", "source_dataset": "org/x", "sha": "sha1",
         "note": "NaN"})
    rc, rep = c.export_check()
    check("f1-nan-string-still-valid", rc == 0 and c.failures(rep) == [],
          f"exit={rc} failures={c.failures(rep)}")

    # 4. 1e999 is RFC-8259-grammar-legal (overflows double, but not a
    #    nonstandard literal) -> still valid
    c = Corpus(root, "f1-bigexp"); c.materialize()
    _extend_with_sourced_row(
        c,
        '{"full_code": "x", "source_dataset": "org/x", "sha": "sha1", "n": 1e999}',
        {"full_code": "x", "source_dataset": "org/x", "sha": "sha1",
         "n": float("inf")})
    rc, rep = c.export_check()
    check("f1-1e999-grammar-legal-still-valid", rc == 0 and c.failures(rep) == [],
          f"exit={rc} failures={c.failures(rep)}")

    # 5. -Infinity in eval.jsonl blocks the eval view at line 1
    c = Corpus(root, "f1-inf-eval"); c.materialize()
    (c.cat_dir / "eval.jsonl").write_text(
        '{"full_code": "x", "source_dataset": "org/x", "sha": "sha1", "n": -Infinity}\n',
        encoding="utf-8")
    rc, rep = c.export_check()
    check("f1-minus-infinity-in-eval", rc == 3 and c.failures(rep) == [
        {"view": "eval.jsonl", "line": 1, "reason": "NONSTANDARD_NUMBER"}],
        f"exit={rc} failures={c.failures(rep)}")

    # 6. CRLF file: NaN on raw line 3 keeps its 1-based line number
    c = Corpus(root, "f1-crlf"); c.materialize()
    p = c.cat_dir / "train.jsonl"
    p.write_bytes(p.read_bytes() + b'\r\n{"full_code": "x", "source_dataset": "org/x",'
                  b' "sha": "sha1", "n": Infinity}\r\n')
    rc, rep = c.export_check()
    check("f1-crlf-line-numbering", rc == 3 and c.failures(rep) == [
        {"view": "train.jsonl", "line": 3, "reason": "NONSTANDARD_NUMBER"}],
        f"exit={rc} failures={c.failures(rep)}")

    # 7. parser limit in eval.jsonl replaces a prior SUCCESSFUL report
    c = Corpus(root, "f1-limit-eval"); c.materialize()
    rc0, rep0 = c.export_check()
    assert rc0 == 0 and rep0["view_failures_total"] == 0
    (c.cat_dir / "eval.jsonl").write_text(
        '{"full_code": "x", "source_dataset": "org/x", "sha": "sha1", "n": '
        + "7" * 5000 + "}\n", encoding="utf-8")
    rc, rep = c.export_check()
    check("f1-parser-limit-eval-replaces-prior-report",
          rc == 3 and c.failures(rep) == [{"view": "eval.jsonl", "line": 1,
                                           "reason": "PARSER_LIMIT"}]
          and rep["generated_at"] != rep0["generated_at"]
          and rep["view_failures_total"] == 1,
          f"exit={rc} failures={c.failures(rep)} replaced={rep['generated_at'] != rep0['generated_at']}")


# ------------------------------------------------------------- F2 probes

def f2_probes(root: Path) -> None:
    # 8. torn state schema_json -> STREAM_IDENTITY_MISSING (exit 3)
    c = Corpus(root, "f2-torn-state"); c.materialize()
    c.db.conn.execute(
        "UPDATE harvested_datasets SET schema_json=? WHERE dataset_id=? AND category=?",
        ("not json{", "org/x", c.cat))
    c.db.conn.commit()
    rc, rep = c.export_check()
    check("f2-torn-state-schema-json", rc == 3
          and c.entry(rep)["reason"] == "STREAM_IDENTITY_MISSING",
          f"exit={rc} reason={c.entry(rep)['reason']}")

    # 9. sidecar records_staged=0 against a retained staging file
    c = Corpus(root, "f2-zero-vs-retained"); c.materialize()
    sc = json.loads(gh._provenance_path(c.cat_dir, "org/x", c.sha).read_text(encoding="utf-8"))
    sc["records_staged"] = 0
    gh._atomic_write_json(gh._provenance_path(c.cat_dir, "org/x", c.sha), sc)
    rc, rep = c.export_check()
    check("f2-zero-records-vs-retained-staging", rc == 3
          and c.entry(rep)["reason"] == "STAGING_EVIDENCE_MISMATCH",
          f"exit={rc} reason={c.entry(rep)['reason']}")

    # 10. staging file deleted, sidecar still claims 1 record
    c = Corpus(root, "f2-staging-gone"); c.materialize()
    gh._corpus_staging_path(c.cat_dir, "org/x", c.sha).unlink()
    rc, rep = c.export_check()
    check("f2-staging-deleted", rc == 3
          and c.entry(rep)["reason"] == "STAGING_EVIDENCE_MISMATCH",
          f"exit={rc} reason={c.entry(rep)['reason']}")

    # 11. sidecar with the CORRECT hash but unpinned flags still blocks
    c = Corpus(root, "f2-hash-ok-unpinned")
    c.sidecar_payload = sidecar("org/x", c.sha, revision_pinned_preview=False,
                                revision_pinned_bulk=False)
    c.materialize()
    rc, rep = c.export_check()
    check("f2-correct-hash-unpinned-still-blocks", rc == 3
          and c.entry(rep)["reason"] == "REVISION_UNPINNED",
          f"exit={rc} reason={c.entry(rep)['reason']}")

    # 12. config: explicit null in state vs sidecar None -> allowed;
    #     the STRING "default" is a nondefault config -> mismatch
    c = Corpus(root, "f2-config-null"); c.state_schema = {"split": "train", "config": None}
    c.materialize()
    rc, rep = c.export_check()
    check("f2-explicit-null-config-is-default", rc == 0
          and c.entry(rep)["reason"] == "POLICY_RESOLVED", f"exit={rc}")
    c = Corpus(root, "f2-config-default-string")
    c.state_schema = {"split": "train", "config": "default"}
    c.materialize()
    rc, rep = c.export_check()
    check("f2-config-string-default-is-nondefault-mismatch", rc == 3
          and c.entry(rep)["reason"] == "PROVENANCE_MISMATCH",
          f"exit={rc} reason={c.entry(rep)['reason']}")

    # 13. --revise-style merge: staging grows, binding must be refreshed
    c = Corpus(root, "f2-revise-refresh"); c.materialize()
    st = gh._corpus_staging_path(c.cat_dir, "org/x", c.sha)
    gh._atomic_write_jsonl(st, [c.rec, record("org/x", c.sha, "merged")])
    rc, rep = c.export_check()
    blocked_before = rc == 3 and c.entry(rep)["reason"] == "STAGING_EVIDENCE_MISMATCH"
    gh._refresh_staging_provenance_binding(c.cat_dir, "org/x", c.sha)
    rc2, rep2 = c.export_check()
    sc = json.loads(gh._provenance_path(c.cat_dir, "org/x", c.sha).read_text(encoding="utf-8"))
    check("f2-revise-binding-refresh",
          blocked_before and rc2 == 0 and sc["records_staged"] == 2
          and sc["staging_sha256"] == gh._file_sha256(st),
          f"before=({rc},{c.entry(rep)['reason']}) after=({rc2}) records_staged={sc['records_staged']}")

    # 14. pinned retry that re-stages the SAME content under pinned
    #     evidence is the legitimate positive path: the gate may approve
    #     ONLY because the sidecar truthfully describes the CURRENT
    #     staging bytes (count + hash + pins all match). The audit's
    #     attack was a ZERO-yield retry re-describing retained rows
    #     (covered by the committed test and probe 9).
    out_root = root / "out-dupzero"
    db = HarvesterStateDB(str(root / "state-dupzero.db"))
    cat_dir = out_root / "physics"
    cfgp = root / "cfg_dupzero.yaml"
    cfgp.write_text(
        "harvester:\n  top_k: 5\n  max_samples_per_dataset: 50\n"
        "  eval_holdout_ratio: 0.1\n"
        f'  output_dir: "{out_root.as_posix()}"\n'
        f'  state_db: "{(root / "state-dupzero.db").as_posix()}"\n'
        '  local_llm:\n    model: "m"\n    base_url: "http://127.0.0.1:1/v1"\n'
        '    api_key: "k"\n  license_allowlist:\n    - "mit"\n'
        "categories:\n  physics:\n    search_query: \"physics code\"\n"
        '    modality: "text"\n', encoding="utf-8")

    def compat_loader(ds_id, split="train", streaming=True):
        return iter([{"content": "dup row"}])

    harvest_category("physics", {"search_query": "q", "modality": "text"},
                     harvest_cfg(out_root), _API([_DS("org/dz", "sha1", "2026-01-01")]),
                     db, dataset_loader=compat_loader)
    sc_path = gh._provenance_path(cat_dir, "org/dz", "sha1")
    st_path = gh._corpus_staging_path(cat_dir, "org/dz", "sha1")
    sc1 = json.loads(sc_path.read_text(encoding="utf-8"))
    assert sc1["records_staged"] == 1 and sc1["revision_pinned_bulk"] is False
    rc0 = gh.run(["--config", str(cfgp), "--export-check"])
    rep0 = json.loads((out_root / "export_gate_report.json").read_text(encoding="utf-8"))
    ent0 = [e for e in rep0["categories"]["physics"]["contributors"]
            if e["dataset_id"] == "org/dz"][0]
    assert rc0 == 3 and ent0["reason"] == "REVISION_UNPINNED"
    assert gh.run(["--config", str(cfgp), "--recover", "org/dz",
                   "--category", "physics"]) == 0

    def pinned_retry_loader(ds_id, split="train", streaming=True, revision=None):
        return iter([{"content": "dup row"}])

    harvest_category("physics", {"search_query": "q", "modality": "text"},
                     harvest_cfg(out_root), _API([_DS("org/dz", "sha1", "2026-01-01")]),
                     db, dataset_loader=pinned_retry_loader)
    row = db.dataset_row("org/dz", "physics")
    sc2 = json.loads(sc_path.read_text(encoding="utf-8"))
    staged = [json.loads(l) for l in st_path.read_text(encoding="utf-8").splitlines() if l.strip()]
    rc = gh.run(["--config", str(cfgp), "--export-check"])
    rep = json.loads((out_root / "export_gate_report.json").read_text(encoding="utf-8"))
    ent = [e for e in rep["categories"]["physics"]["contributors"]
           if e["dataset_id"] == "org/dz"][0]
    truthful = (
        sc2["revision_pinned_preview"] is True and sc2["revision_pinned_bulk"] is True
        and sc2["records_staged"] == len(staged)
        and sc2["staging_sha256"] == gh._file_sha256(st_path)
    )
    check("f2-pinned-restage-sidecar-truthful-for-current-bytes",
          truthful and rc == 0 and ent["reason"] == "POLICY_RESOLVED",
          f"status={row['status']} pins={sc2['revision_pinned_bulk']} "
          f"count={sc2['records_staged']}=={len(staged)} "
          f"hash_match={sc2['staging_sha256'] == gh._file_sha256(st_path)} "
          f"exit={rc} reason={ent['reason']}")
    db.close()

    # 15. version-bump zero-yield withholds the old revision from the views
    out_root = root / "out-bumpzero"
    db = HarvesterStateDB(str(root / "state-bumpzero.db"))
    cat_dir = out_root / "physics"
    cfgp = root / "cfg_bumpzero.yaml"
    cfgp.write_text(
        "harvester:\n  top_k: 5\n  max_samples_per_dataset: 50\n"
        "  eval_holdout_ratio: 0.1\n"
        f'  output_dir: "{out_root.as_posix()}"\n'
        f'  state_db: "{(root / "state-bumpzero.db").as_posix()}"\n'
        '  local_llm:\n    model: "m"\n    base_url: "http://127.0.0.1:1/v1"\n'
        '    api_key: "k"\n  license_allowlist:\n    - "mit"\n'
        "categories:\n  physics:\n    search_query: \"physics code\"\n"
        '    modality: "text"\n', encoding="utf-8")

    def l1(ds_id, split="train", streaming=True, revision=None):
        return iter([{"content": "v1 row"}])

    harvest_category("physics", {"search_query": "q", "modality": "text"},
                     harvest_cfg(out_root), _API([_DS("org/bz", "sha1", "2026-01-01")]),
                     db, dataset_loader=l1)
    old_staging = gh._corpus_staging_path(cat_dir, "org/bz", "sha1")
    old_sidecar = gh._provenance_path(cat_dir, "org/bz", "sha1")
    assert old_staging.exists() and old_sidecar.exists()
    train = cat_dir / "train.jsonl"
    views_before = train.read_text(encoding="utf-8") + (cat_dir / "eval.jsonl").read_text(encoding="utf-8")
    assert "v1 row" in views_before

    def l2(ds_id, split="train", streaming=True, revision=None):
        return iter([{"content": "x" * 9000}])  # zero-yield at the new sha

    harvest_category("physics", {"search_query": "q", "modality": "text"},
                     harvest_cfg(out_root), _API([_DS("org/bz", "sha2", "2026-02-01")]),
                     db, dataset_loader=l2)
    views_after = train.read_text(encoding="utf-8") + (cat_dir / "eval.jsonl").read_text(encoding="utf-8")
    new_sidecar = gh._provenance_path(cat_dir, "org/bz", "sha2")
    sc2 = json.loads(new_sidecar.read_text(encoding="utf-8")) if new_sidecar.exists() else None
    rc = gh.run(["--config", str(cfgp), "--export-check"])
    rep = json.loads((out_root / "export_gate_report.json").read_text(encoding="utf-8"))
    check("f2-version-bump-zero-yield-withholds-old-revision",
          "v1 row" not in views_after and not old_staging.exists()
          and not old_sidecar.exists()
          and sc2 is not None and sc2["records_staged"] == 0
          and rc == 0 and rep["contributors_total"] == 0,
          f"old_in_views={'v1 row' in views_after} old_staging={old_staging.exists()} "
          f"new_sidecar_records_staged={sc2['records_staged'] if sc2 else None} exit={rc} "
          f"contributors={rep['contributors_total']}")
    db.close()


def main() -> int:
    root = Path(tempfile.mkdtemp(prefix="p0p1-iter3-qa-"))
    print(f"probe root: {root}")
    f1_probes(root)
    f2_probes(root)
    failed = [r for r in RESULTS if not r[1]]
    print(f"\n{len(RESULTS) - len(failed)}/{len(RESULTS)} probes passed")
    shutil.rmtree(root, ignore_errors=True)
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
