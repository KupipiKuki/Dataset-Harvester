# QAQC independent probe for DEFER-UNVERIFIED-1 (iteration 1).
# Written by QAQC (GLM-5.3-Flash) — does NOT reuse the coder's script logic.
# Covers: archive byte-exactness + line map + integrity, ledger/provenance
# fields, duplicate-report ingestion, flag shapes, gate behaviour,
# idempotency/re-materialization, migration v9->v10, preservation, lock,
# path safety, the unterminated-train-tail boundary ruling, the actual
# write-order crash window, and absolute-path / 0-0-archive judgment items.
import hashlib
import json
import sqlite3
import sys
import tempfile
from datetime import datetime
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
import gemma_dataset_harvester as gh
from gemma_dataset_harvester import HarvesterStateDB

ROOT = Path(tempfile.mkdtemp(prefix="defer-qaqc-"))
RESULTS = []


def check(name, cond, detail=""):
    RESULTS.append((name, bool(cond), detail))
    print(f"[{'PASS' if cond else 'FAIL'}] {name}" + (f" -- {detail}" if detail else ""))


def rec(ds, sha, tag):
    return {"full_code": f"def {tag}():\n    return 1\n", "source_dataset": ds,
            "sha": sha, "header": f"# {tag}"}


def line(r, term="\n"):
    return (json.dumps(r, ensure_ascii=False) + term).encode("utf-8")


def segments(data: bytes):
    """The module's own newline-exact segment model, re-sliced by QAQC."""
    segs, i, n = [], 0, len(data)
    while i < n:
        j = i
        while j < n and data[j] not in (0x0A, 0x0D):
            j += 1
        if j < n:
            term = data[j:j + 2] if data[j:j + 2] == b"\r\n" else data[j:j + 1]
        else:
            term = b""
        segs.append(data[i:j] + term)
        i = j + max(len(term), 1)
    return segs


def make_cfg(name, cats):
    out_root = ROOT / f"out_{name}"
    db_path = ROOT / f"state_{name}.db"
    cfgp = ROOT / f"cfg_{name}.yaml"
    cat_block = "".join(
        f'  {c}:\n    search_query: "{c} code"\n    modality: "text"\n' for c in cats)
    cfgp.write_text(
        "harvester:\n  top_k: 5\n  max_samples_per_dataset: 50\n  eval_holdout_ratio: 0.1\n"
        f'  output_dir: "{out_root.as_posix()}"\n  state_db: "{db_path.as_posix()}"\n'
        '  local_llm:\n    model: "m"\n    base_url: "http://127.0.0.1:1/v1"\n    api_key: "k"\n'
        '  license_allowlist:\n    - "mit"\n'
        f"categories:\n{cat_block}", encoding="utf-8")
    return cfgp, out_root, db_path


def defer_argv(cfgp, ds, cat=None, note="qa rationale", by="qa verifier", dup=None):
    argv = ["--config", str(cfgp), "--defer-source", ds]
    if cat:
        argv += ["--category", cat]
    argv += ["--defer-note", note, "--deferred-by", by]
    if dup is not None:
        argv += ["--duplicate-report", dup]
    return argv


def ledger_dump(db_path):
    db = HarvesterStateDB(str(db_path))
    try:
        rows = db.conn.execute("SELECT * FROM deferred_sources").fetchall()
    finally:
        db.close()
    return rows


# ============================== A. byte-exactness + line map + integrity
cfgp, out_root, db_path = make_cfg("byte", ["physics"])
cat_dir = out_root / "physics"
cat_dir.mkdir(parents=True)
keep_lf = line(rec("org/keep", "shaK", "k1"))                          # LF
gone_crlf = line(rec("org/defer", "shaR", "d1"), "\r\n")               # CRLF removed
gone_old = line(rec("org/defer", "shaOLD", "d2"))                      # old revision removed
keep_crlf = line(rec("org/keep", "shaK", "k2"), "\r\n")
keep_cr = line(rec("org/keep", "shaK", "k3"), "\r")                    # lone CR survivor
torn = b"{torn json,,,\r\n"                                            # torn survivor
blank = b"\n"                                                          # blank survivor
undec = b"\xff\xfe broken utf8\n"                                      # undecodable survivor
tail_unterm = line(rec("org/defer", "shaR", "d3"), "")                 # unterminated train tail
train_orig = keep_lf + gone_crlf + gone_old + keep_crlf + keep_cr + torn + blank + undec + tail_unterm
eval_gone_crlf = line(rec("org/defer", "shaR", "e1"), "\r\n")
eval_gone = line(rec("org/defer", "shaR", "e2"))                       # LF removed eval row
eval_keep = line(rec("org/keep", "shaK", "e3"))
eval_orig = eval_gone_crlf + eval_gone + eval_keep
(cat_dir / "train.jsonl").write_bytes(train_orig)
(cat_dir / "eval.jsonl").write_bytes(eval_orig)

expected_removed = gone_crlf + gone_old + tail_unterm + eval_gone_crlf + eval_gone
rc = gh.run(defer_argv(cfgp, "org/defer", "physics"))
check("A1 defer rc 0", rc == 0, f"rc={rc}")

check("A2 survivors byte-verbatim (mixed CRLF/LF/CR/torn/blank/undecodable)",
      (cat_dir / "train.jsonl").read_bytes() == keep_lf + keep_crlf + keep_cr + torn + blank + undec)
check("A3 eval view keeps its survivor byte-verbatim, never deleted",
      (cat_dir / "eval.jsonl").exists()
      and (cat_dir / "eval.jsonl").read_bytes() == eval_keep)
# fully-deferred view (only defer rows) is emptied, not deleted:
cfgp_b, out_b, db_b = make_cfg("emptied", ["physics"])
cb = out_b / "physics"
cb.mkdir(parents=True)
(cb / "train.jsonl").write_bytes(b"")
(cb / "eval.jsonl").write_bytes(eval_gone_crlf + eval_gone)
assert gh.run(defer_argv(cfgp_b, "org/defer", "physics")) == 0
check("A3b fully-deferred eval view EMPTIED not deleted",
      (cb / "eval.jsonl").exists() and (cb / "eval.jsonl").read_bytes() == b""
      and len(list((cb / "deferred").glob("*.jsonl"))) == 1)
archives = sorted((cat_dir / "deferred").glob("*.jsonl"))
check("A4 exactly one archive", len(archives) == 1, str([p.name for p in archives]))
archive = archives[0]
check("A5 archive == removed raw segments (train then eval, file order)",
      archive.read_bytes() == expected_removed)
check("A6 archive name slugged, no raw separators", "/" not in archive.name
      and "\\" not in archive.name and ".." not in archive.name
      and archive.name.startswith("org_defer__") and "@" in archive.name)

sidecar_p = Path(str(archive) + ".provenance.json")
prov = json.loads(sidecar_p.read_text(encoding="utf-8"))
train_segs = segments(train_orig)
eval_segs = segments(eval_orig)
locs = prov["removed_lines"]
rebuilt = b"".join(
    (train_segs if l["view"] == "train.jsonl" else eval_segs)[l["line"] - 1] for l in locs)
check("A7 provenance line map reconstructs the original removed segments",
      rebuilt == archive.read_bytes(),
      f"locs={[(l['view'], l['line']) for l in locs]}")
check("A8 line map is archive-ordered train-then-eval",
      [(l["view"], l["line"]) for l in locs] == [
          ("train.jsonl", 2), ("train.jsonl", 3), ("train.jsonl", 9),
          ("eval.jsonl", 1), ("eval.jsonl", 2)])
check("A9 no .tmp residue", not list(cat_dir.rglob("*.tmp")))

db = HarvesterStateDB(str(db_path))
entry = db.get_deferred_source("org/defer", "physics")
raw_profile_col = db.conn.execute(
    "SELECT duplicate_profile FROM deferred_sources").fetchone()[0]
tables_fresh = {r[0] for r in db.conn.execute(
    "SELECT name FROM sqlite_master WHERE type='table'")}
user_version_fresh = db.conn.execute("PRAGMA user_version").fetchone()[0]
db.close()
digest = hashlib.sha256(archive.read_bytes()).hexdigest()
check("A10 archive sha256 == ledger == sidecar, bytes agree",
      digest == entry["archive_sha256"] == prov["archive_sha256"]
      and archive.stat().st_size == entry["archive_bytes"] == prov["archive_bytes"])

# --- B. ledger/provenance field completeness
check("B1 ledger fields complete",
      entry["dataset_id"] == "org/defer"
      and entry["category"] == "physics"
      and entry["revision"] == "shaOLD"          # sorted-first distinct view-row sha
      and entry["rows_deferred_train"] == 3
      and entry["rows_deferred_eval"] == 2
      and Path(entry["archive_path"]).exists()
      and entry["deferred_by"] == "qa verifier"
      and entry["note"] == "qa rationale"
      and entry["status"] == "pending-verification",
      f"revision={entry['revision']}")
parsed = datetime.fromisoformat(entry["deferred_at"])
check("B2 deferred_at UTC-aware ISO", parsed.utcoffset() is not None, entry["deferred_at"])
check("B3 revision_evidence=view_rows + full view_revisions set (no state row)",
      prov["revision_evidence"] == "view_rows"
      and prov["view_revisions"] == ["shaOLD", "shaR"]
      and prov["revision"] == "shaOLD")
check("B4 provenance carries status/verification_attempts/deferral_history/identity/note",
      prov["status"] == "pending-verification"
      and prov["verification_attempts"] == []
      and prov["deferral_history"] == []
      and prov["deferred_by"] == "qa verifier" and prov["note"] == "qa rationale"
      and prov["schema"] == "deferred-source.v1")
check("B5 duplicate_profile absent -> SQL NULL + note (counts never invented)",
      raw_profile_col is None and entry["duplicate_profile"] is None
      and prov["duplicate_profile"] is None
      and "not supplied" in prov["duplicate_profile_note"])
check("B6 ledger archive_path is absolute (judgment item)",
      Path(entry["archive_path"]).is_absolute(), entry["archive_path"])

# --- boundary ruling evidence: unterminated train tail -> eval row
boundary = tail_unterm + eval_gone_crlf
two_objs_one_line = (boundary.count(b"full_code") == 2
                     and b"}{" in boundary
                     and boundary.count(b"\r\n") == 1 and boundary.endswith(b"\r\n"))
# and the direct line-parseability proof over the whole archive
parse_errors = []
for ln in archive.read_bytes().splitlines():
    try:
        json.loads(ln.decode("utf-8"))
    except Exception:
        parse_errors.append(ln[:40])
check("A11 boundary demonstrated: unterminated train tail + first eval row "
      "form ONE physical line (two JSON objects) — the archive is NOT "
      "line-parseable JSONL",
      two_objs_one_line and len(parse_errors) >= 1,
      f"bad-lines={parse_errors}")

# ============================== C. duplicate-report ingestion
cfgp2, out2, db2p = make_cfg("dup", ["physics"])
c2 = out2 / "physics"
c2.mkdir(parents=True)
blob2 = line(rec("org/defer", "shaR", "d1")) + line(rec("org/keep", "shaK", "k1"))
(c2 / "train.jsonl").write_bytes(blob2)
(c2 / "eval.jsonl").write_bytes(b"")
per_class = {k: 7 for k in gh.DUP_CLASSES}
block = {"rows": 42, "train": 36, "eval": 6, "rows_with_duplicates": dict(per_class),
         "internal": dict(per_class), "cross_source": dict(per_class), "unique_rows": 42}
good_report = {"schema": gh.DUP_REPORT_SCHEMA_VERSION, "mode": "duplicate-report",
               "threshold": 0.9, "sources": {"org/defer": block, "org/other": {"rows": 1}}}
good_p = ROOT / "good_dup.json"
good_p.write_text(json.dumps(good_report), encoding="utf-8")

rc = gh.run(defer_argv(cfgp2, "org/defer", "physics", dup=str(good_p)))
db = HarvesterStateDB(str(db2p))
e2 = db.get_deferred_source("org/defer", "physics")
db.close()
arch2 = sorted((c2 / "deferred").glob("*.jsonl"))[0]
prov2 = json.loads(Path(str(arch2) + ".provenance.json").read_text(encoding="utf-8"))
check("C1 valid report: exact sources[dataset] block in ledger AND provenance",
      rc == 0 and e2["duplicate_profile"] == block and prov2["duplicate_profile"] == block)
check("C2 note names the report path", "good_dup.json" in prov2["duplicate_profile_note"])

cases = {
    "missing.json": None,
    "garbage.json": "\x00 not json",
    "wrongschema.json": json.dumps({**good_report, "schema": 999}),
    "wrongmode.json": json.dumps({**good_report, "mode": "export-check"}),
    "nosources.json": json.dumps({"schema": 1, "mode": "duplicate-report"}),
    "good.json": None,
}
ok_all = True
for name, content in cases.items():
    if content is not None:
        (ROOT / name).write_text(content, encoding="utf-8")
    (c2 / "train.jsonl").write_bytes(blob2)  # restore a strippable row
    before_dump = ledger_dump(db2p)
    n_archives_before = len(list((c2 / "deferred").glob("*.jsonl")))
    try:
        gh.run(defer_argv(cfgp2, "org/defer", "physics", dup=str(ROOT / name)))
        raised = False
    except ValueError:
        raised = True
    after_dump = ledger_dump(db2p)
    untouched = (c2 / "train.jsonl").read_bytes() == blob2
    no_new_archive = len(list((c2 / "deferred").glob("*.jsonl"))) == n_archives_before
    if not (raised and untouched and no_new_archive and before_dump == after_dump):
        ok_all = False
        print(f"   case {name}: raised={raised} untouched={untouched} "
              f"no_new_archive={no_new_archive} ledger_same={before_dump == after_dump}")
check("C3 six invalid/missing-source variants: loud ValueError, no view/archive/ledger change", ok_all)

# duplicate-report PATH without --defer-source, and with --export-check
try:
    gh.run(["--config", str(cfgp2), "--duplicate-report", str(good_p)])
    refused = False
except ValueError:
    refused = True
check("C4 --duplicate-report PATH alone refused before work",
      refused and not (out2 / "duplicate_report.json").exists())
try:
    gh.run(["--config", str(cfgp2), "--export-check", "--duplicate-report", str(good_p)])
    refused2 = False
except ValueError:
    refused2 = True
check("C5 --duplicate-report PATH with --export-check refused", refused2)

# ============================== D. flag shapes: bare audit still works
cfgp3, out3, db3p = make_cfg("audit", ["physics"])
c3 = out3 / "physics"
c3.mkdir(parents=True)
(c3 / "train.jsonl").write_bytes(line(rec("org/a", "shaA", "a1")) + line(rec("org/b", "shaB", "b1"), "\r\n"))
rc = gh.run(["--config", str(cfgp3), "--duplicate-report"])
rep = json.loads((out3 / "duplicate_report.json").read_text(encoding="utf-8"))
check("D1 bare --duplicate-report runs the audit (rc 0, report written, sources both)",
      rc == 0 and rep["mode"] == "duplicate-report" and set(rep["sources"]) == {"org/a", "org/b"})
try:
    gh.run(defer_argv(cfgp3, "org/a", "physics") + ["--duplicate-report"])
    refused3 = False
except ValueError:
    refused3 = True
check("D2 bare flag + --defer-source refused before work", refused3
      and not (c3 / "deferred").exists() and not db3p.exists())

# ============================== E. gate: contributor drop + section + rc 0
cfgp4, out4, db4p = make_cfg("gate", ["biology"])
c4 = out4 / "biology"
c4.mkdir(parents=True)
blobs = b"".join(line(rec("maximkayo/biology_default_guacomole",
                          "50257098bad1bd9aa246d6e1b1bb2b6bf6416e49", f"b{i}")) for i in range(3))
(c4 / "train.jsonl").write_bytes(blobs)
(c4 / "eval.jsonl").write_bytes(b"")
rc_pre = gh.run(["--config", str(cfgp4), "--export-check"])
rep_pre = json.loads((out4 / "export_gate_report.json").read_text(encoding="utf-8"))
contrib_pre = [e["dataset_id"] for e in rep_pre["categories"]["biology"]["contributors"]]
rc_defer = gh.run(defer_argv(cfgp4, "maximkayo/biology_default_guacomole", "biology"))
rc_post = gh.run(["--config", str(cfgp4), "--export-check"])
rep_post = json.loads((out4 / "export_gate_report.json").read_text(encoding="utf-8"))
d = rep_post["deferred_sources"]
check("E1 pre-gate blocked (STATE_MISSING, rc 3), post-defer gate rc 0",
      rc_pre == gh.RUN_EXIT_EXPORT_BLOCKED == 3
      and contrib_pre == ["maximkayo/biology_default_guacomole"]
      and rc_defer == 0 and rc_post == 0
      and rep_post["categories"]["biology"]["contributors"] == [])
check("E2 deferred_sources section carries the evidence",
      len(d) == 1 and d[0]["revision"] == "50257098bad1bd9aa246d6e1b1bb2b6bf6416e49"
      and d[0]["rows_deferred_train"] == 3 and Path(d[0]["archive_path"]).exists()
      and d[0]["archive_sha256"] == hashlib.sha256(Path(d[0]["archive_path"]).read_bytes()).hexdigest()
      and d[0]["status"] == "pending-verification")
check("E3 archive preserved every gated row byte-exactly",
      Path(d[0]["archive_path"]).read_bytes() == blobs)
check("E4 retired_sources section key still present and independent",
      rep_post["retired_sources"] == [] and "retired_sources" in rep_post)

# ============================== F. idempotency + re-materialization
cfgp5, out5, db5p = make_cfg("idem", ["physics"])
c5 = out5 / "physics"
c5.mkdir(parents=True)
d1 = line(rec("org/defer", "shaR", "d1"))
k1 = line(rec("org/keep", "shaK", "k1"))
(c5 / "train.jsonl").write_bytes(d1 + k1)
(c5 / "eval.jsonl").write_bytes(b"")
assert gh.run(defer_argv(cfgp5, "org/defer", "physics")) == 0
a1 = sorted((c5 / "deferred").glob("*.jsonl"))[0]
blob_a1 = a1.read_bytes()
side_a1 = Path(str(a1) + ".provenance.json").read_bytes()
db = HarvesterStateDB(str(db5p))
led1 = db.get_deferred_source("org/defer", "physics")
db.close()
views1 = ((c5 / "train.jsonl").read_bytes(), (c5 / "eval.jsonl").read_bytes())
listing1 = sorted(p.name for p in (c5 / "deferred").iterdir())
rc2 = gh.run(defer_argv(cfgp5, "org/defer", "physics", note="different", by="other"))
listing2 = sorted(p.name for p in (c5 / "deferred").iterdir())
db = HarvesterStateDB(str(db5p))
led1b = db.get_deferred_source("org/defer", "physics")
n_rows = db.conn.execute("SELECT count(*) FROM deferred_sources").fetchone()[0]
db.close()
check("F1 re-defer idempotent: rc 0, views identical, no new archive, ledger untouched",
      rc2 == 0 and (c5 / "train.jsonl").read_bytes() == views1[0]
      and (c5 / "eval.jsonl").read_bytes() == views1[1]
      and listing1 == listing2 and led1 == led1b and n_rows == 1)
# re-materialize
d2 = line(rec("org/defer", "shaR2", "d2"), "\r\n")
(c5 / "train.jsonl").write_bytes(d1 + d2)
assert gh.run(defer_argv(cfgp5, "org/defer", "physics")) == 0
archives5 = sorted((c5 / "deferred").glob("*.jsonl"))
a2 = [p for p in archives5 if p != a1][0]
db = HarvesterStateDB(str(db5p))
led2 = db.get_deferred_source("org/defer", "physics")
db.close()
prov_a2 = json.loads(Path(str(a2) + ".provenance.json").read_text(encoding="utf-8"))
check("F2 re-materialization: distinct second archive, first preserved byte-identical, ledger upserted",
      len(archives5) == 2 and a1.read_bytes() == blob_a1
      and Path(str(a1) + ".provenance.json").read_bytes() == side_a1
      and led2["archive_path"] == str(a2) and led2["archive_sha256"] != led1["archive_sha256"])
check("F3 deferral_history chains the prior archive sha",
      [h["archive_sha256"] for h in prov_a2["deferral_history"]] == [led1["archive_sha256"]])
(c5 / "train.jsonl").write_bytes(d1)
assert gh.run(defer_argv(cfgp5, "org/defer", "physics")) == 0
archives5b = sorted((c5 / "deferred").glob("*.jsonl"))
a3 = [p for p in archives5b if p not in (a1, a2)][0]
prov_a3 = json.loads(Path(str(a3) + ".provenance.json").read_text(encoding="utf-8"))
check("F4 third event chains BOTH priors",
      [h["archive_sha256"] for h in prov_a3["deferral_history"]]
      == [led1["archive_sha256"], prov_a2["archive_sha256"]])

# ============================== G. migration fresh + existing v9
db = HarvesterStateDB(str(ROOT / "fresh_migration.db"))
tv = db.conn.execute("PRAGMA user_version").fetchone()[0]
db.close()
check("G1 fresh DB: user_version 10, deferred_sources present", tv == gh.SCHEMA_VERSION == 10
      and "deferred_sources" in tables_fresh, f"uv={tv}")
cfgp6, out6, db6p = make_cfg("mig", ["physics"])
db = HarvesterStateDB(str(db6p))
db.record_result("org/keep", "physics", "downloads", "shaK", "2026-01-01", "HARVESTED", license="mit")
db.set_retired_source("org/gone", "physics", "shaG", 5, 2, "ops", "was retired")
db.close()
conn = sqlite3.connect(str(db6p))
conn.execute("DROP TABLE deferred_sources")
conn.execute("PRAGMA user_version = 9")
conn.commit()
conn.close()
db = HarvesterStateDB(str(db6p))
tables_mig = {r[0] for r in db.conn.execute("SELECT name FROM sqlite_master WHERE type='table'")}
uv = db.conn.execute("PRAGMA user_version").fetchone()[0]
state_ok = db.dataset_row("org/keep", "physics")["status"] == "HARVESTED"
retired_ok = db.get_retired_source("org/gone", "physics")["rows_removed_train"] == 5
db.close()
check("G2 existing v9 DB migrates in place: table back, v10, data intact",
      "deferred_sources" in tables_mig and uv == 10 and state_ok and retired_ok)
check("G3 exact migrated table set == the fresh-DB table set (pin parity)",
      tables_mig == tables_fresh,
      f"delta={sorted(tables_mig ^ tables_fresh)}")
(c := out6 / "physics").mkdir(parents=True, exist_ok=True)
(c / "train.jsonl").write_bytes(line(rec("org/keep", "shaK", "k1")))
rc = gh.run(defer_argv(cfgp6, "org/keep", "physics"))
db = HarvesterStateDB(str(db6p))
post = db.get_deferred_source("org/keep", "physics")
db.close()
check("G4 CLI lever works on the migrated DB", rc == 0 and post is not None
      and post["rows_deferred_train"] == 1)

# ============================== H. preservation (file-tree diff)
cfgp7, out7, db7p = make_cfg("preserve", ["physics"])
c7 = out7 / "physics"
c7.mkdir(parents=True)
db = HarvesterStateDB(str(db7p))
keep_rows7 = [rec("org/keep", "shaK", f"k{i}") for i in (1, 2)]
defer_rows7 = [rec("org/defer", "shaR", f"d{i}") for i in (1, 2)]
(c7 / "train.jsonl").write_bytes(b"".join(line(r) for r in keep_rows7 + defer_rows7[:1]))
(c7 / "eval.jsonl").write_bytes(line(defer_rows7[1]))
(c7 / "staging").mkdir(exist_ok=True)
sp = gh._corpus_staging_path(c7, "org/defer", "shaR")
gh._atomic_write_jsonl(sp, defer_rows7)
gh._atomic_write_json(gh._provenance_path(c7, "org/defer", "shaR"),
                      {"schema": gh.PROVENANCE_SCHEMA_VERSION, "dataset_id": "org/defer",
                       "revision": "shaR", "split": "train", "split_role": "train",
                       "config": None, "source_row_locator": gh._SOURCE_ROW_LOCATOR,
                       "rows_scanned": 2, "records_staged": 2, "quarantined_staged": 0,
                       "scan_truncated": False, "transform_version": gh.HARVESTER_VERSION,
                       "revision_pinned_preview": True, "revision_pinned_bulk": True,
                       "staging_sha256": gh._file_sha256(sp),
                       "written_at": "2026-12-05T00:00:00+00:00"})
db.record_result("org/defer", "physics", "downloads", "shaR", "2026-01-01", "HARVESTED",
                 records_saved=2, schema_map={"split": "train"}, license="mit")
db.close()
(c7 / "quarantine.jsonl").write_bytes(line(rec("org/w", "shaQ", "q1")))
(c7 / "revised.jsonl").write_bytes(line(rec("org/w", "shaV", "v1")))
db = HarvesterStateDB(str(db7p))
state_before = db.dataset_row("org/defer", "physics")
db.close()
watch = {p: p.read_bytes() for p in sorted(out7.rglob("*")) if p.is_file()}
assert gh.run(defer_argv(cfgp7, "org/defer", "physics")) == 0
after = {p: p.read_bytes() for p in sorted(out7.rglob("*")) if p.is_file()}
changed = {p for p in watch if p in after and watch[p] != after[p]}
added = set(after) - set(watch)
removed = set(watch) - set(after)
db = HarvesterStateDB(str(db7p))
state_after = db.dataset_row("org/defer", "physics")
db.close()
check("H1 only views changed; only deferred/ archive+sidecar added; nothing removed",
      changed == {c7 / "train.jsonl", c7 / "eval.jsonl"}
      and removed == set() and len(added) == 2
      and all(p.parent == c7 / "deferred" for p in added),
      f"changed={sorted(str(p.relative_to(out7)) for p in changed)} added={len(added)}")
check("H2 staging + sidecar + quarantine + revised + state row byte-identical",
      all(after.get(p, watch[p]) == watch[p] for p in watch
          if "staging" in p.parts or p.name in ("quarantine.jsonl", "revised.jsonl"))
      and state_before == state_after)
check("H3 no .tmp residue", not list(out7.rglob("*.tmp")))

# ============================== I. lock discipline
cfgp8, out8, db8p = make_cfg("lock", ["physics"])
c8 = out8 / "physics"
c8.mkdir(parents=True)
blob8 = line(rec("org/defer", "shaR", "d1")) + line(rec("org/keep", "shaK", "k1"))
(c8 / "train.jsonl").write_bytes(blob8)
lock_path = gh._run_lock_path({"state_db": str(db8p)})
lock_path.parent.mkdir(parents=True, exist_ok=True)
lock_path.write_text(json.dumps({"pid": 4242, "mode": "harvest"}), encoding="utf-8")
rc = gh.run(defer_argv(cfgp8, "org/defer", "physics"))
check("I1 held lock -> RUN_EXIT_LOCKED(2), nothing moved/created",
      rc == gh.RUN_EXIT_LOCKED == 2 and (c8 / "train.jsonl").read_bytes() == blob8
      and not (c8 / "deferred").exists() and not db8p.exists())
lock_path.unlink()
rc = gh.run(defer_argv(cfgp8, "org/defer", "physics"))
check("I2 works after release; lock not left behind", rc == 0 and not lock_path.exists())

# ============================== J. path safety
cfgp9, out9, db9p = make_cfg("slug", ["physics"])
c9 = out9 / "physics"
c9.mkdir(parents=True)
adversarial = ["../evil", "a/b/../c", "c:\\d", "..", "or g|h:.."]
for k, ds in enumerate(adversarial):
    with open(c9 / "train.jsonl", "ab") as fh:
        fh.write(line(rec(ds, f"shaS{k}", f"s{k}")))
ok = True
for ds in adversarial:
    if gh.run(defer_argv(cfgp9, ds, "physics")) != 0:
        ok = False
        print(f"   defer rc != 0 for {ds!r}")
archives9 = sorted((c9 / "deferred").glob("*.jsonl"))
check("J1 adversarial ids defer inertly under deferred/",
      ok and len(archives9) == len(adversarial)
      and all(a.parent == c9 / "deferred" for a in archives9)
      and all("/" not in a.name and "\\" not in a.name and ".." not in a.name
              and not a.name.startswith(".") for a in archives9)
      and not (out9 / "evil.jsonl").exists())
# empty dataset id: CLI refuses; direct slug is still inert
try:
    gh.run(defer_argv(cfgp9, "", "physics"))
    refused_blank = False
except ValueError:
    refused_blank = True
slug_empty = gh._defer_archive_slug("", "sha")
check("J2 blank dataset id refused pre-work; direct empty slug inert",
      refused_blank and "/" not in slug_empty and ".." not in slug_empty
      and "\\" not in slug_empty, f"slug('')={slug_empty!r}")

# ============================== K. write-order crash window (judgment item)
order = []
real_strip = gh._strip_dataset_view_rows
real_blob = gh._atomic_write_blob


def spy_strip(path, ds):
    r = real_strip(path, ds)
    if r[0]:
        order.append(f"rewrite:{path.name}")
    return r


def spy_blob(path, blob):
    order.append(f"write:{path.parent.name}/")
    return real_blob(path, blob)


cfgp10, out10, db10p = make_cfg("crash", ["physics"])
c10 = out10 / "physics"
c10.mkdir(parents=True)
(c10 / "train.jsonl").write_bytes(line(rec("org/defer", "shaR", "d1")))
(c10 / "eval.jsonl").write_bytes(b"")
gh._strip_dataset_view_rows = spy_strip
gh._atomic_write_blob = spy_blob
try:
    gh.run(defer_argv(cfgp10, "org/defer", "physics"))
finally:
    gh._strip_dataset_view_rows = real_strip
    gh._atomic_write_blob = real_blob
rewrite_idx = [i for i, o in enumerate(order) if o.startswith("rewrite:")]
write_idx = [i for i, o in enumerate(order) if o.startswith("write:deferred/")]
check("K1 actual order: view REWRITES happen BEFORE the archive blob write",
      len(rewrite_idx) >= 1 and len(write_idx) >= 1 and max(rewrite_idx) < min(write_idx),
      f"order={order}")


# crash simulation: raise on the archive write AFTER the strips happened
def boom(path, blob):
    raise OSError("simulated crash")


cfgp12, out12, db12p = make_cfg("crash2", ["physics"])
c12 = out12 / "physics"
c12.mkdir(parents=True)
(c12 / "train.jsonl").write_bytes(line(rec("org/defer", "shaR", "d1")))
(c12 / "eval.jsonl").write_bytes(b"")
gh._atomic_write_blob = boom
crashed = False
try:
    gh.run(defer_argv(cfgp12, "org/defer", "physics"))
except OSError:
    crashed = True
finally:
    gh._atomic_write_blob = real_blob
db = HarvesterStateDB(str(db12p))
led = db.get_deferred_source("org/defer", "physics")
db.close()
views_state = ((c12 / "train.jsonl").read_bytes(), (c12 / "eval.jsonl").read_bytes())
check("K2 crash window proven: rows already stripped from the views, "
      "no archive, no ledger row",
      crashed and views_state == (b"", b"") and led is None)
if led is None:
    rc_after = gh.run(defer_argv(cfgp12, "org/defer", "physics"))
    db = HarvesterStateDB(str(db12p))
    led_after = db.get_deferred_source("org/defer", "physics")
    db.close()
    print(f"   re-defer after simulated crash: rc={rc_after}, ledger row={led_after}"
          f" (None = the deferral event was lost from views+ledger; "
          f"rows recoverable from staging only)")

# ============================== L. 0/0 empty archive (judgment item)
cfgp11, out11, db11p = make_cfg("ghost", ["physics"])
(out11 / "physics").mkdir(parents=True)
db = HarvesterStateDB(str(db11p))
db.record_result("org/ghost", "physics", "downloads", "shaG", "2026-01-01", "HARVESTED")
db.close()
rc = gh.run(defer_argv(cfgp11, "org/ghost", "physics"))
arch11 = sorted((out11 / "physics" / "deferred").glob("*.jsonl"))
db = HarvesterStateDB(str(db11p))
led11 = db.get_deferred_source("org/ghost", "physics")
db.close()
check("L1 state-known viewless dataset: 0/0 event with an EMPTY archive (precedent parity)",
      rc == 0 and len(arch11) == 1 and arch11[0].read_bytes() == b""
      and led11["rows_deferred_train"] == 0 and led11["rows_deferred_eval"] == 0
      and led11["archive_bytes"] == 0)

print()
failed = [name for name, ok_, _ in RESULTS if not ok_]
print(f"QAQC PROBE: {len(RESULTS) - len(failed)}/{len(RESULTS)} checks passed")
if failed:
    print("FAILED:", failed)
    sys.exit(1)
print("QAQC PROBE: ALL PASS")
