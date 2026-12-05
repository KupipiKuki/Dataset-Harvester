"""HARDEN-2 iteration 1 — QAQC independent probe.

Runs the firsthand checks the QAQC handoff §6 requires, with helpers
re-implemented here (independent of the coder's test file):

  P1  order spy: archive-blob + provenance precede any view rewrite;
      the deferred_sources ledger row lands last (exact sequence).
  P2  _plan_dataset_view_strip is read-only and returns the exact
      survivor bytes / removed segments; _strip_dataset_view_rows and
      the retirement lever write exactly the planned survivors.
  P3  crash window A at the view writer: views keep rows, archive +
      provenance exist, no ledger; a re-run strips, records, duplicate
      archive stands, ledger points at the completing event, no row loss.
  P4  crash window B at set_deferred_source: views stripped, archive +
      provenance exist, no ledger; re-run recovers the ledger verbatim
      from the orphan provenance; no new archive.
  P5  recovery honesty: a malformed sidecar AND an archive-gone sidecar
      are refused loudly with no ledger row.
  P6  re-defer crash-B residual: crash after a RE-defer strip (prior
      ledger exists) leaves the new archive/provenance orphaned, the
      ledger stale on the prior event, rows preserved; re-run is the
      idempotent no-op (judgment item, not an acceptance failure).
  P7  re-materialization history chain on the normal path.
  P8  gate: contributor dropped + deferred_sources section.

Read-only on the repo; all artifacts land in a temp dir.
"""

import json
import sys
import tempfile
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO))

import gemma_dataset_harvester as gh
from gemma_dataset_harvester import HarvesterStateDB

NOTE = "qaqc harden-2 probe note"
BY = "QAQC probe (independent)"
PASS = []
FAIL = []


def check(name, cond, detail=""):
    (PASS if cond else FAIL).append((name, detail))
    print(("PASS " if cond else "FAIL ") + name + ((" -- " + detail) if detail else ""))


def yaml_cfg(root, name, out_root, db_path, cats):
    p = root / f"cfg_{name}.yaml"
    cat_block = "".join(
        f'  {c}:\n    search_query: "{c} code"\n    modality: "text"\n' for c in cats
    )
    p.write_text(
        "harvester:\n  top_k: 5\n  max_samples_per_dataset: 50\n"
        "  eval_holdout_ratio: 0.1\n"
        f'  output_dir: "{out_root.as_posix()}"\n'
        f'  state_db: "{db_path.as_posix()}"\n'
        '  local_llm:\n    model: "m"\n    base_url: "http://127.0.0.1:1/v1"\n'
        '    api_key: "k"\n  license_allowlist:\n    - "mit"\n'
        f"categories:\n{cat_block}",
        encoding="utf-8",
    )
    return p


def rec(ds, sha, tag):
    return {
        "full_code": f"def fn_{tag}():\n    return 1\n",
        "source_dataset": ds,
        "sha": sha,
        "header": f"# {tag}",
    }


def line(rec_, term="\n"):
    return (json.dumps(rec_, ensure_ascii=False) + term).encode("utf-8")


def argv(cfg, ds, cat):
    return [
        "--config", str(cfg), "--defer-source", ds,
        "--category", cat, "--defer-note", NOTE, "--deferred-by", BY,
    ]


def ledger(db_path, ds, cat):
    db = HarvesterStateDB(str(db_path))
    try:
        return db.get_deferred_source(ds, cat)
    finally:
        db.close()


def main():
    tmp = Path(tempfile.mkdtemp(prefix="harden2_qaqc_"))
    print(f"[probe root] {tmp}")

    out = tmp / "out"
    db_path = tmp / "state.db"
    cfg = yaml_cfg(tmp, "p", out, db_path, ["physics"])
    phy = out / "physics"
    phy.mkdir(parents=True)
    deferred = phy / "deferred"

    keep = line(rec("org/keep", "shaK", "k1"))
    rows = b"".join(line(rec("org/ds", "shaD", f"d{i}")) for i in (1, 2))
    eval_row = line(rec("org/ds", "shaD", "e1"), "\r\n")

    # ---------------- P1: order spy (independent implementation)
    (phy / "train.jsonl").write_bytes(rows + keep)
    (phy / "eval.jsonl").write_bytes(eval_row)
    order = []
    real_blob = gh._atomic_write_blob
    real_json = gh._atomic_write_json
    real_set = gh.HarvesterStateDB.set_deferred_source

    def spy_blob(p, blob):
        if p.parent == deferred:
            order.append("archive-blob")
        elif p.name in ("train.jsonl", "eval.jsonl"):
            order.append(f"view:{p.name}")
        else:
            order.append(f"blob-other:{p.name}")
        return real_blob(p, blob)

    def spy_json(p, payload):
        order.append("provenance" if p.parent == deferred else f"json-other:{p.name}")
        return real_json(p, payload)

    def spy_set(self, *a, **k):
        order.append("ledger")
        return real_set(self, *a, **k)

    gh._atomic_write_blob = spy_blob
    gh._atomic_write_json = spy_json
    gh.HarvesterStateDB.set_deferred_source = spy_set
    try:
        rc = gh.run(argv(cfg, "org/ds", "physics"))
    finally:
        gh._atomic_write_blob = real_blob
        gh._atomic_write_json = real_json
        gh.HarvesterStateDB.set_deferred_source = real_set
    check("P1 rc==0", rc == 0, f"rc={rc}")
    check(
        "P1 exact order archive-blob,provenance,view:train,view:eval,ledger",
        order == ["archive-blob", "provenance", "view:train.jsonl", "view:eval.jsonl", "ledger"],
        f"order={order}",
    )
    check("P1 views stripped after the event", (phy / "train.jsonl").read_bytes() == keep
          and (phy / "eval.jsonl").read_bytes() == b"")

    # ---------------- P2: planner read-only; strip + retirement reuse
    p2 = tmp / "p2"
    p2.mkdir()
    k1 = line(rec("org/keep", "shaK", "k1"))
    g1 = line(rec("org/ds", "shaD", "d1"), "\r\n")
    g2 = line(rec("org/ds", "shaOLD", "d2"), "")  # unterminated tail
    view = p2 / "train.jsonl"
    view.write_bytes(k1 + g1 + k1 + g2)
    before = view.read_bytes()
    n, shas, segs, survivors = gh._plan_dataset_view_strip(view, "org/ds")
    check("P2 planner counts/shas", (n, shas) == (2, ["shaD", "shaOLD"]), f"{n} {shas}")
    check("P2 planner segments", segs == [(2, g1), (4, g2)])
    check("P2 planner survivors exact", survivors == k1 + k1)
    check("P2 planner read-only (bytes unchanged, no .tmp)",
          view.read_bytes() == before and not list(p2.glob("*.tmp")))
    out2 = gh._strip_dataset_view_rows(view, "org/ds")
    check("P2 strip reuses the plan", out2 == (2, ["shaD", "shaOLD"], segs))
    check("P2 strip wrote the planned survivors", view.read_bytes() == survivors)
    # retirement lever: same bytes through _retire_strip_view_rows
    view2 = p2 / "eval.jsonl"
    view2.write_bytes(k1 + g1 + k1 + g2)
    n3, shas3 = gh._retire_strip_view_rows(view2, "org/ds")
    check("P2 retirement lever bytes identical",
          n3 == 2 and shas3 == ["shaD", "shaOLD"] and view2.read_bytes() == survivors)

    # ---------------- P3: crash window A (view writer raises)
    crash_rows = b"".join(line(rec("org/crashA", "shaC", f"c{i}")) for i in (1, 2))
    crash_eval = line(rec("org/crashA", "shaC", "ce"), "\r\n")
    (phy / "train.jsonl").write_bytes(crash_rows + keep)
    (phy / "eval.jsonl").write_bytes(crash_eval)
    views_before_a = (phy / "train.jsonl").read_bytes()

    def crash_views(p, blob):
        if p.name in ("train.jsonl", "eval.jsonl"):
            raise OSError("qaqc crash A at the view rewrite")
        return real_blob(p, blob)

    gh._atomic_write_blob = crash_views
    try:
        raised_a = False
        try:
            gh.run(argv(cfg, "org/crashA", "physics"))
        except OSError as exc:
            raised_a = "qaqc crash A at the view rewrite" in str(exc)
    finally:
        gh._atomic_write_blob = real_blob
    check("P3 injected crash raised", raised_a)
    check("P3 views still hold the rows", (phy / "train.jsonl").read_bytes() == views_before_a
          and (phy / "eval.jsonl").read_bytes() == crash_eval)
    a_arch = sorted(deferred.glob("org_crashA*.jsonl"))
    check("P3 archive + provenance exist, no ledger",
          len(a_arch) == 1
          and Path(str(a_arch[0]) + ".provenance.json").exists()
          and a_arch[0].read_bytes() == crash_rows + crash_eval
          and ledger(db_path, "org/crashA", "physics") is None)
    cap = []
    rc = gh.run(argv(cfg, "org/crashA", "physics"))
    check("P3 re-run rc==0", rc == 0)
    check("P3 re-run strips", (phy / "train.jsonl").read_bytes() == keep
          and (phy / "eval.jsonl").read_bytes() == b"")
    a_arch2 = sorted(deferred.glob("org_crashA*.jsonl"))
    check("P3 duplicate archive allowed (both stand, rows preserved)",
          len(a_arch2) == 2 and all(a.read_bytes() == crash_rows + crash_eval for a in a_arch2)
          and all(Path(str(a) + ".provenance.json").exists() for a in a_arch2))
    e = ledger(db_path, "org/crashA", "physics")
    check("P3 ledger at the completing event",
          e is not None and Path(e["archive_path"]) not in [a for a in a_arch]
          and Path(e["archive_path"]) in a_arch2
          and e["archive_sha256"] == gh._file_sha256(Path(e["archive_path"]))
          and (e["rows_deferred_train"], e["rows_deferred_eval"]) == (2, 1))
    # crash-A orphan history: the crashed orphan is NOT chained (judgment item)
    prov_a = json.loads(Path(str(e["archive_path"]) + ".provenance.json")
                        .read_text(encoding="utf-8"))
    check("P3(judgment) crash-A history not chained (documented residual)",
          prov_a["deferral_history"] == [])

    # ---------------- P4: crash window B (set_deferred_source raises)
    lost_t = line(rec("org/lost", "shaL", "l1"))
    lost_e = line(rec("org/lost", "shaL", "l2"), "\r\n")
    (phy / "train.jsonl").write_bytes(lost_t + keep)
    (phy / "eval.jsonl").write_bytes(lost_e)

    def boom(self, *a, **k):
        raise RuntimeError("qaqc crash B at the ledger write")

    gh.HarvesterStateDB.set_deferred_source = boom
    try:
        raised_b = False
        try:
            gh.run(argv(cfg, "org/lost", "physics"))
        except RuntimeError as exc:
            raised_b = "qaqc crash B at the ledger write" in str(exc)
    finally:
        gh.HarvesterStateDB.set_deferred_source = real_set
    check("P4 injected crash raised", raised_b)
    check("P4 views stripped", (phy / "train.jsonl").read_bytes() == keep
          and (phy / "eval.jsonl").read_bytes() == b"")
    b_arch = sorted(deferred.glob("org_lost*.jsonl"))
    check("P4 orphan archive + provenance, no ledger",
          len(b_arch) == 1 and b_arch[0].read_bytes() == lost_t + lost_e
          and Path(str(b_arch[0]) + ".provenance.json").exists()
          and ledger(db_path, "org/lost", "physics") is None)
    listing_before = sorted(p.name for p in deferred.iterdir())
    rc = gh.run(argv(cfg, "org/lost", "physics"))
    check("P4 re-run rc==0", rc == 0)
    check("P4 no new archive (listing unchanged)",
          sorted(p.name for p in deferred.iterdir()) == listing_before)
    e = ledger(db_path, "org/lost", "physics")
    prov_b = json.loads(Path(str(b_arch[0]) + ".provenance.json").read_text(encoding="utf-8"))
    check("P4 ledger recovered verbatim from the sidecar",
          e is not None
          and e["revision"] == prov_b["revision"] == "shaL"
          and e["archive_path"] == prov_b["archive_path"] == str(b_arch[0])
          and e["archive_sha256"] == prov_b["archive_sha256"]
          and e["archive_bytes"] == prov_b["archive_bytes"]
          and (e["rows_deferred_train"], e["rows_deferred_eval"])
          == (prov_b["rows_deferred_train"], prov_b["rows_deferred_eval"]) == (1, 1)
          and e["deferred_by"] == prov_b["deferred_by"] == BY
          and e["note"] == prov_b["note"] == NOTE
          and e["deferred_at"] == prov_b["deferred_at"]
          and e["status"] == prov_b["status"] == "pending-verification"
          and e["duplicate_profile"] == prov_b["duplicate_profile"] is None)

    # ---------------- P5: malformed / archive-gone sidecars refused
    broken_arch = deferred / "org_broken__x__20261205T000000000000Z.jsonl"
    broken_arch.write_bytes(line(rec("org/broken", "shaB", "b1")))
    gone_arch = deferred / "org_gone__x__20261205T000000000001Z.jsonl"
    gone_arch.write_bytes(line(rec("org/gone", "shaG", "g1")))
    side_bad = Path(str(broken_arch) + ".provenance.json")
    side_bad.write_text(json.dumps({
        "schema": gh.DEFER_PROVENANCE_SCHEMA, "dataset_id": "org/broken",
        "category": "physics", "revision": "shaB",
        "rows_deferred_train": 1, "rows_deferred_eval": 0,
        "archive_path": str(broken_arch), "archive_sha256": "not-a-sha",
        "archive_bytes": broken_arch.stat().st_size, "duplicate_profile": None,
        "deferred_by": BY, "note": NOTE,
        "deferred_at": "2026-12-05T00:00:00+00:00",
        "status": "pending-verification"}), encoding="utf-8")
    side_gone = Path(str(gone_arch) + ".provenance.json")
    side_gone.write_text(json.dumps({
        "schema": gh.DEFER_PROVENANCE_SCHEMA, "dataset_id": "org/gone",
        "category": "physics", "revision": "shaG",
        "rows_deferred_train": 1, "rows_deferred_eval": 0,
        "archive_path": str(gone_arch), "archive_sha256": gh._file_sha256(gone_arch),
        "archive_bytes": gone_arch.stat().st_size, "duplicate_profile": None,
        "deferred_by": BY, "note": NOTE,
        "deferred_at": "2026-12-05T00:00:01+00:00",
        "status": "pending-verification"}), encoding="utf-8")
    gone_arch.unlink()  # archive gone, sidecar remains
    (phy / "train.jsonl").write_bytes(b"")
    (phy / "eval.jsonl").write_bytes(b"")
    rc = gh.run(argv(cfg, "org/broken", "physics"))
    rc2 = gh.run(argv(cfg, "org/gone", "physics"))
    check("P5 malformed+archive-gone refused loudly, no ledger",
          rc == 0 and rc2 == 0
          and ledger(db_path, "org/broken", "physics") is None
          and ledger(db_path, "org/gone", "physics") is None)

    # ---------------- P6: re-defer crash-B residual (judgment item)
    # normal first defer, re-materialize, then crash the RE-defer at the ledger
    d_rows = line(rec("org/redef", "shaRD", "r1")) + line(rec("org/redef", "shaRD", "r2"))
    (phy / "train.jsonl").write_bytes(d_rows + keep)
    (phy / "eval.jsonl").write_bytes(b"")
    assert gh.run(argv(cfg, "org/redef", "physics")) == 0
    first = ledger(db_path, "org/redef", "physics")
    prior_archives = sorted(deferred.glob("org_redef*.jsonl"))
    (phy / "train.jsonl").write_bytes(d_rows + keep)  # re-materialize
    gh.HarvesterStateDB.set_deferred_source = boom
    try:
        raised_c = False
        try:
            gh.run(argv(cfg, "org/redef", "physics"))
        except RuntimeError:
            raised_c = True
    finally:
        gh.HarvesterStateDB.set_deferred_source = real_set
    check("P6 re-defer crash raised", raised_c)
    check("P6 rows preserved in the views until the crash? (stripped: window B)",
          (phy / "train.jsonl").read_bytes() == keep)
    new_arch = sorted(deferred.glob("org_redef*.jsonl"))
    check("P6 new orphan archive + sidecar stand with the rows",
          len(new_arch) == len(prior_archives) + 1
          and new_arch[-1].read_bytes() == d_rows
          and Path(str(new_arch[-1]) + ".provenance.json").exists())
    stale = ledger(db_path, "org/redef", "physics")
    check("P6 ledger still points at the PRIOR event (stale, rows not lost)",
          stale is not None and stale["archive_path"] == first["archive_path"]
          and Path(stale["archive_path"]).read_bytes() == d_rows)
    listing6 = sorted(p.name for p in deferred.iterdir())
    rc = gh.run(argv(cfg, "org/redef", "physics"))
    check("P6 re-run is the idempotent no-op (recovery predicate not entered)",
          rc == 0 and sorted(p.name for p in deferred.iterdir()) == listing6
          and ledger(db_path, "org/redef", "physics")["archive_path"]
          == first["archive_path"])

    # ---------------- P7: re-materialization history chain (normal path)
    h_rows = line(rec("org/hist", "shaH", "h1")) + line(rec("org/hist", "shaH", "h2"))
    (phy / "train.jsonl").write_bytes(h_rows + keep)
    (phy / "eval.jsonl").write_bytes(b"")
    assert gh.run(argv(cfg, "org/hist", "physics")) == 0
    # re-materialize + re-defer twice
    for _ in range(2):
        (phy / "train.jsonl").write_bytes(h_rows + keep)
        assert gh.run(argv(cfg, "org/hist", "physics")) == 0
    h_arch = sorted(deferred.glob("org_hist*.jsonl"))
    e = ledger(db_path, "org/hist", "physics")
    prov_h = json.loads(Path(str(e["archive_path"]) + ".provenance.json")
                        .read_text(encoding="utf-8"))
    hist = prov_h["deferral_history"]
    check("P7 three archives; history chains both priors",
          len(h_arch) == 3 and len(hist) == 2
          and hist[-1]["archive_sha256"]
          == json.loads(Path(str(h_arch[1]) + ".provenance.json")
                        .read_text(encoding="utf-8"))["archive_sha256"]
          and e["archive_path"] == str(h_arch[2]))

    # ---------------- P8: gate drops the contributor + deferred_sources section
    # (stage a fully VALID contributor for org/keep: staging + pinned
    # provenance sidecar + state row, the iter5 fixture shape)
    keep_staged = [rec("org/keep", "shaK", "k1"), rec("org/keep", "shaK", "k2")]
    (phy / "staging").mkdir(parents=True, exist_ok=True)
    st_path = gh._corpus_staging_path(phy, "org/keep", "shaK")
    gh._atomic_write_jsonl(st_path, keep_staged)
    gh._atomic_write_json(
        gh._provenance_path(phy, "org/keep", "shaK"),
        {
            "schema": gh.PROVENANCE_SCHEMA_VERSION,
            "dataset_id": "org/keep", "revision": "shaK", "split": "train",
            "split_role": "train", "config": None,
            "source_row_locator": gh._SOURCE_ROW_LOCATOR,
            "rows_scanned": 2, "records_staged": 2,
            "quarantined_staged": 0, "scan_truncated": False,
            "transform_version": gh.HARVESTER_VERSION,
            "revision_pinned_preview": True, "revision_pinned_bulk": True,
            "staging_sha256": gh._file_sha256(st_path),
            "written_at": "2026-12-04T00:00:00+00:00",
        },
    )
    db8 = HarvesterStateDB(str(db_path))
    db8.record_result("org/keep", "physics", "downloads", "shaK", "2026-01-01",
                      "HARVESTED", records_saved=2,
                      schema_map={"split": "train"}, license="mit")
    db8.close()
    (phy / "train.jsonl").write_bytes(b"".join(line(r) for r in keep_staged))
    (phy / "eval.jsonl").write_bytes(b"")
    rc = gh.run(["--config", str(cfg), "--export-check"])
    report = json.loads((out / "export_gate_report.json").read_text(encoding="utf-8"))
    ids = [c["dataset_id"] for c in report["categories"]["physics"]["contributors"]]
    check("P8 gate: deferred ids not contributors; section present; rc==0",
          rc == 0 and "org/ds" not in ids and "org/hist" not in ids
          and "org/crashA" not in ids and "org/keep" in ids
          and report.get("deferred_sources") is not None
          and any(d["dataset_id"] == "org/ds" for d in report["deferred_sources"]),
          f"rc={rc} ids={ids}")

    print()
    print(f"PROBE ROOT: {tmp}")
    print(f"PASS {len(PASS)} / FAIL {len(FAIL)}")
    if FAIL:
        for name, detail in FAIL:
            print(f"  FAIL: {name} :: {detail}")
    print("RESULT:", "ALL-CHECKS-PASSED" if not FAIL else "CHECKS-FAILED")
    return 0 if not FAIL else 1


if __name__ == "__main__":
    sys.exit(main())
