# DEFER-UNVERIFIED-1 firsthand proof (coder, iteration 1)
# Builds a fixture output tree with a CLEAN gate, staging, a provenance
# sidecar, quarantine.jsonl, revised.jsonl and a RETIRED source; defers
# one source; proves EXACTLY the views + archive + ledger + report
# changed; then re-materializes and proves a second archive lands while
# the first is preserved byte-identically. One-off script per the
# handoff fence (task code lives in the module).
import hashlib
import json
import shutil
import sys
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
import gemma_dataset_harvester as gh
from gemma_dataset_harvester import HarvesterStateDB

root = Path(tempfile.mkdtemp(prefix="defer-firsthand-"))
out_root = root / "out"
db_path = root / "state.db"
cats = ["python"]
cat_block = "".join(f'  {c}:\n    search_query: "{c} code"\n    modality: "text"\n' for c in cats)
cfgp = root / "cfg.yaml"
cfgp.write_text(
    "harvester:\n  top_k: 5\n  max_samples_per_dataset: 50\n  eval_holdout_ratio: 0.1\n"
    f'  output_dir: "{out_root.as_posix()}"\n  state_db: "{db_path.as_posix()}"\n'
    '  local_llm:\n    model: "m"\n    base_url: "http://127.0.0.1:1/v1"\n    api_key: "k"\n'
    '  license_allowlist:\n    - "mit"\n'
    f"categories:\n{cat_block}", encoding="utf-8")

cat_dir = out_root / "python"
cat_dir.mkdir(parents=True)


def rec(ds, sha, tag):
    return {"full_code": f"def {tag}():\n    return 1\n", "source_dataset": ds, "sha": sha, "header": f"# {tag}"}


def line(r, term="\n"):
    return (json.dumps(r, ensure_ascii=False) + term).encode("utf-8")


db = HarvesterStateDB(str(db_path))
keep_rows = [rec("iamtarun/python_code_instructions_18k_alpaca", "shaKEEP", f"k{i}") for i in (1, 2, 3)]
defer_rows = [rec("CodeT5SmallCAPS/CAPS_Python", "70d4d73872f42366c00cddbc578259ad386ea715", f"d{i}") for i in (1, 2)]
retire_rows = [rec("org/already-retired", "shaRET", "r1")]
(cat_dir / "train.jsonl").write_bytes(b"".join(line(r) for r in keep_rows[:2] + defer_rows[:1] + retire_rows))
(cat_dir / "eval.jsonl").write_bytes(b"".join(line(r, "\r\n") for r in keep_rows[2:] + defer_rows[1:]))


def stage(ds, sha, rows):
    (cat_dir / "staging").mkdir(parents=True, exist_ok=True)
    sp = gh._corpus_staging_path(cat_dir, ds, sha)
    gh._atomic_write_jsonl(sp, rows)
    gh._atomic_write_json(gh._provenance_path(cat_dir, ds, sha), {
        "schema": gh.PROVENANCE_SCHEMA_VERSION, "dataset_id": ds, "revision": sha,
        "split": "train", "split_role": "train", "config": None,
        "source_row_locator": gh._SOURCE_ROW_LOCATOR, "rows_scanned": len(rows),
        "records_staged": len(rows), "quarantined_staged": 0, "scan_truncated": False,
        "transform_version": gh.HARVESTER_VERSION, "revision_pinned_preview": True,
        "revision_pinned_bulk": True, "staging_sha256": gh._file_sha256(sp),
        "written_at": "2026-12-04T00:00:00+00:00"})
    db.record_result(ds, "python", "downloads", sha, "2026-01-01", "HARVESTED",
                     records_saved=len(rows), schema_map={"split": "train"}, license="mit")


stage("iamtarun/python_code_instructions_18k_alpaca", "shaKEEP", keep_rows)
stage("CodeT5SmallCAPS/CAPS_Python", "70d4d73872f42366c00cddbc578259ad386ea715", defer_rows)
db.record_result("org/already-retired", "python", "downloads", "shaRET", "2026-01-01", "HARVESTED")
db.set_retired_source("org/already-retired", "python", "shaRET", 1, 0, "ops", "prior SRC-RETIRE-1 event")
(cat_dir / "quarantine.jsonl").write_bytes(line(rec("org/whatever", "shaQ", "q1")))
(cat_dir / "revised.jsonl").write_bytes(line(rec("org/whatever", "shaV", "v1")))
db.close()

# clean pre-state gate (retired row removed its view line first)
assert gh.run(["--config", str(cfgp), "--retire-source", "org/already-retired",
               "--retire-note", "prior", "--retired-by", "ops"]) == 0
rc = gh.run(["--config", str(cfgp), "--export-check"])
report = json.loads((out_root / "export_gate_report.json").read_text(encoding="utf-8"))
print("PRE gate rc:", rc, "| contributors:",
      sorted(e["dataset_id"] for e in report["categories"]["python"]["contributors"]),
      "| deferred_sources key present:", "deferred_sources" in report)
assert rc == 0

watch = sorted(p for p in out_root.rglob("*") if p.is_file())
before_files = {p: p.read_bytes() for p in watch}
db = HarvesterStateDB(str(db_path))
before_ledger = {"retired": db.list_retired_sources(), "deferred": db.list_deferred_sources(),
                 "state": db.dataset_row("CodeT5SmallCAPS/CAPS_Python", "python")}
db.close()

rc = gh.run(["--config", str(cfgp), "--defer-source", "CodeT5SmallCAPS/CAPS_Python",
             "--defer-note", (NOTE := "unverifiable until cross-source check; archive preserved"),
             "--deferred-by", "Jason Cheers (operator, owner)"])
print("DEFER rc:", rc)
after_files = {p: p.read_bytes() for p in sorted(p for p in out_root.rglob("*") if p.is_file())}
changed = {p for p in before_files if p in after_files and before_files[p] != after_files[p]}
added = set(after_files) - set(before_files)
removed = set(before_files) - set(after_files)
print("changed files:", sorted(str(p.relative_to(out_root)) for p in changed))
print("added files:", sorted(str(p.relative_to(out_root)) for p in added))
print("removed files:", sorted(str(p.relative_to(out_root)) for p in removed))
assert changed == {cat_dir / "train.jsonl", cat_dir / "eval.jsonl"}, changed
assert removed == set()
assert len(added) == 2 and all(
    p.parent == cat_dir / "deferred" for p in added), sorted(map(str, added))

db = HarvesterStateDB(str(db_path))
after_ledger = {"retired": db.list_retired_sources(), "deferred": db.list_deferred_sources(),
                "state": db.dataset_row("CodeT5SmallCAPS/CAPS_Python", "python")}
db.close()
assert after_ledger["retired"] == before_ledger["retired"]
assert after_ledger["state"] == before_ledger["state"]  # incl. sha/status bytes
arch = after_ledger["deferred"][0]
first_archive_blob = Path(arch["archive_path"]).read_bytes()
first_archive_sidecar = Path(str(arch["archive_path"]) + ".provenance.json").read_bytes()
print("LEDGER row:", {k: arch[k] for k in ("dataset_id", "category", "revision", "rows_deferred_train",
      "rows_deferred_eval", "archive_sha256", "archive_bytes", "duplicate_profile", "status")})
prov = json.loads(Path(arch["archive_path"] + ".provenance.json").read_text(encoding="utf-8"))
print("PROVENANCE keys:", sorted(prov))
print("removed_lines:", prov["removed_lines"], "| history:", prov["deferral_history"])

# untouched neighbours (staging file, sidecar, quarantine, revised)
for p in watch:
    if ("staging" in p.parts) or p.name in ("quarantine.jsonl", "revised.jsonl"):
        assert p.read_bytes() == before_files[p], p
print("staging + sidecar + quarantine + revised bytes: UNTOUCHED")
train_after = (cat_dir / "train.jsonl").read_bytes()
assert train_after.count(b"CAPS_Python") == 0 and train_after.count(b"iamtarun") == 2
print("deferred dataset absent from views; survivors intact")

# the post-defer gate: report changes, exits 0, both sections stand
rc = gh.run(["--config", str(cfgp), "--export-check"])
report2 = json.loads((out_root / "export_gate_report.json").read_text(encoding="utf-8"))
print("POST gate rc:", rc, "| contributors:",
      sorted(e["dataset_id"] for e in report2["categories"]["python"]["contributors"]),
      "| deferred:", [d["dataset_id"] for d in report2["deferred_sources"]],
      "| retired still:", [r["dataset_id"] for r in report2["retired_sources"]])
assert rc == 0
assert [e["dataset_id"] for e in report2["categories"]["python"]["contributors"]] == [
    "iamtarun/python_code_instructions_18k_alpaca"]
assert len(report2["deferred_sources"]) == 1 and len(report2["retired_sources"]) == 1

# --- re-materialization: a future compaction brings the rows back
d1 = line(rec("CodeT5SmallCAPS/CAPS_Python", "70d4d73872f42366c00cddbc578259ad386ea715", "d1"))
d2 = line(rec("CodeT5SmallCAPS/CAPS_Python", "newsha2", "d2"), "\r\n")
(cat_dir / "train.jsonl").write_bytes(train_after + d1 + d2)
assert gh.run(["--config", str(cfgp), "--defer-source", "CodeT5SmallCAPS/CAPS_Python",
               "--defer-note", NOTE, "--deferred-by", "Jason Cheers (operator, owner)"]) == 0
archives = sorted((cat_dir / "deferred").glob("*.jsonl"))
print("archives after re-materialization:", [p.name for p in archives])
assert len(archives) == 2
# the FIRST archive + sidecar are byte-preserved
assert Path(arch["archive_path"]).read_bytes() == first_archive_blob
assert Path(str(arch["archive_path"]) + ".provenance.json").read_bytes() == first_archive_sidecar
second = [p for p in archives if p.name != Path(arch["archive_path"]).name][0]
prov2 = json.loads(Path(str(second) + ".provenance.json").read_text(encoding="utf-8"))
print("NEW archive bytes == re-materialized rows:", second.read_bytes() == d1 + d2)
print("deferral_history now:", [h["archive_sha256"][:12] for h in prov2["deferral_history"]])
assert prov2["deferral_history"][0]["archive_sha256"] == arch["archive_sha256"]
db = HarvesterStateDB(str(db_path))
rows = db.list_deferred_sources()
db.close()
assert len(rows) == 1 and rows[0]["archive_path"] == str(second)
print("RE-MATERIALIZATION: second archive created, first preserved, ledger upserted, history chained")
shutil.rmtree(root, ignore_errors=True)
print("FIRSTHAND: ALL PASS")
