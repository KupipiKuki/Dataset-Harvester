"""EXEC-1B QAQC evidence: end-to-end opt-in harvest (B6 manifest/stats semantics,
B7 export-surface invariance, B8 pins) on CRAFTED data only.

Runs the real CLI (gh.run) with `verifier: python_io_exec` over a crafted
dataset and checks:
  * the manifest entry key order (the stats key at its FIXED END position);
  * the stats values;
  * REWRITTEN each scan (a later scan reports only its own figures);
  * DROPPED by a later zero-attempt scan (the EXEC-1A staleness precedent);
  * the sparse key ABSENT when the strategy is off;
  * the export surface: the staged record field set, the staging bytes,
    the surface sha and the target-only dedup key are UNCHANGED by the
    strategy verdict (io_exec vs the default python_ast run);
  * INFORMATIONAL ONLY: only the existing 11 statuses appear and
    needs_harvest follows the untouched per-status matrix.

Usage: python exec1b_qa_e2e.py [repo_root]
"""

import json
import shutil
import sys
import tempfile
from pathlib import Path

REPO = Path(sys.argv[1]).resolve() if len(sys.argv) > 1 else Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO))
import gemma_dataset_harvester as gh  # noqa: E402

RESULTS = []


def check(name, ok, detail=""):
    RESULTS.append((name, bool(ok), detail))
    print("[%s] %-70s %s" % ("PASS" if ok else "FAIL", name, detail))


CODE_UPPER = "s = input()\nprint(s.upper())\n"
CODE_LOWER = "s = input()\nprint(s.lower())\n"
CODE_CAP = "s = input()\nprint(s.capitalize())\n"

TEST_MAP = {
    "accept": True, "reason": "code column with tests column", "header_col": None,
    "target_col": "content", "test_col": "tests", "is_raw_code_file": False,
}


class _Card:
    def __init__(self, lic):
        self.license = lic


class _DS:
    def __init__(self, i, sha, lm, card_data=None):
        self.id, self.sha, self.last_modified = i, sha, lm
        self.gated, self.license, self.card_data = False, None, card_data


class _API:
    def __init__(self, items):
        self.items = items

    def list_datasets(self, search=None, sort=None, limit=None, expand=None):
        return list(self.items)


def pair(i, o):
    return repr({"input": i, "output": o})


def write_config(tmp, verifier=None):
    cat = {"search_query": "python code", "modality": "code"}
    if verifier:
        cat["verifier"] = verifier
    cfg = {
        "harvester": {
            "top_k": 20, "max_samples_per_dataset": 50, "eval_holdout_ratio": 0.25,
            "output_dir": str(tmp / "out"), "state_db": str(tmp / "state.db"),
            "license_missing_policy": "allow", "license_allowlist": ["mit"],
            "local_llm": {"model": "gemma3:12b", "base_url": "http://127.0.0.1:1/v1", "api_key": "k"},
        },
        "categories": {"python": cat},
    }
    p = tmp / "categories.yaml"
    p.write_text(json.dumps(cfg), encoding="utf-8")
    return str(p)


def staged_records(tmp):
    recs = []
    staging = tmp / "out" / "python" / "staging"
    if staging.exists():
        for p in sorted(staging.rglob("*.jsonl")):
            if "quarantine" in p.parts:
                continue
            for line in p.read_text(encoding="utf-8").splitlines():
                if line.strip():
                    recs.append(json.loads(line))
    return recs


def main():
    tmp = Path(tempfile.mkdtemp(prefix="exec1b-qa-e2e-"))
    items = [_DS("org/io", "sha1", "2026-01-01", _Card("mit"))]
    streams = {"org/io": [{"content": CODE_UPPER, "tests": pair("abc", "ABC")},
                          {"content": CODE_LOWER, "tests": pair("abc", "ABC")}]}
    gh.HfApi = lambda: _API(items)
    gh.hf_load_dataset = lambda ds_id, split="train", streaming=True: iter(list(streams[ds_id]))
    gh.ask_gemma_schema_map = lambda **kw: dict(TEST_MAP)

    # ---------------- scan 1: io_exec opted in
    cfg = write_config(tmp, "python_io_exec")
    rc = gh.run(["--config", cfg])
    man = json.loads((tmp / "out" / "harvest_manifest.json").read_text(encoding="utf-8"))
    entry = man["datasets"][0]
    check("E2E run() exit 0 with the opt-in spelling", rc == 0, "rc=%s" % rc)
    check("B6 manifest entry: stats key at the FIXED END position",
          list(entry)[-2:] == ["test_payload_census", "executed_test_stats"], str(list(entry)))
    check("B6 manifest stats values (2 attempted / 1 passed / 1 failed)",
          entry["executed_test_stats"] == {
              "records_attempted": 2, "records_passed": 1, "records_failed": 1,
              "pairs_total": 2, "pairs_matched": 1, "gate_rejections": 0, "timeouts": 0},
          json.dumps(entry.get("executed_test_stats")))
    check("B6 the resolved strategy name rides the category summary",
          man["categories"][0]["freshness_strategy"] == "io_exec", str(man["categories"][0].get("freshness_strategy")))

    # ---------------- B7 export surface under io_exec
    recs = staged_records(tmp)
    check("B7 staged record field set == the 7 legacy fields",
          len(recs) == 1 and set(recs[0]) == {
              "domain", "header", "full_code", "unit_tests", "source_dataset", "sha", "harvested_at"},
          str(sorted(recs[0])) if recs else "no records")
    raw = b"".join(p.read_bytes() for p in (tmp / "out" / "python" / "staging").rglob("*.jsonl"))
    check("B7 staging bytes carry no executed_test_stats", b"executed_test_stats" not in raw, "")
    check("B7 dedup key is target-only (content sha of full_code)",
          gh._record_content_sha(recs[0]) == gh._content_sha256(recs[0]["full_code"]), "")
    io_sha = gh._record_surface_sha(recs[0])

    # ---------------- scan 2: rewritten each scan (different content)
    items[0] = _DS("org/io", "sha2", "2026-02-01", _Card("mit"))
    streams["org/io"] = [{"content": CODE_CAP, "tests": pair("d", "D")}]
    gh.run(["--config", cfg])
    man = json.loads((tmp / "out" / "harvest_manifest.json").read_text(encoding="utf-8"))
    entry = man["datasets"][0]
    check("B6 stats REWRITTEN each scan (this scan only, not accumulated)",
          entry["executed_test_stats"] == {
              "records_attempted": 1, "records_passed": 1, "records_failed": 0,
              "pairs_total": 1, "pairs_matched": 1, "gate_rejections": 0, "timeouts": 0},
          json.dumps(entry.get("executed_test_stats")))

    # ---------------- scan 3: a later ZERO-ATTEMPT scan DROPS the key
    items[0] = _DS("org/io", "sha3", "2026-03-01", _Card("mit"))
    streams["org/io"] = [{"content": "x = 1\n", "tests": json.dumps({"tolerance": 1e-6})}]
    gh.run(["--config", cfg])
    man = json.loads((tmp / "out" / "harvest_manifest.json").read_text(encoding="utf-8"))
    entry = man["datasets"][0]
    check("B6 a later ZERO-ATTEMPT scan DROPS the stats key (staleness precedent)",
          "executed_test_stats" not in entry, str(list(entry)))

    # ---------------- strategy OFF -> key absent everywhere
    tmp2 = Path(tempfile.mkdtemp(prefix="exec1b-qa-e2e-off-"))
    items2 = [_DS("org/io", "sha1", "2026-01-01", _Card("mit"))]
    streams2 = {"org/io": [{"content": CODE_UPPER, "tests": pair("abc", "ABC")}]}
    gh.HfApi = lambda: _API(items2)
    gh.hf_load_dataset = lambda ds_id, split="train", streaming=True: iter(list(streams2[ds_id]))
    cfg_off = write_config(tmp2, None)
    gh.run(["--config", cfg_off])
    man2 = json.loads((tmp2 / "out" / "harvest_manifest.json").read_text(encoding="utf-8"))
    e2 = man2["datasets"][0]
    check("B1/B6 strategy OFF -> the stats key is ABSENT from the manifest",
          "executed_test_stats" not in e2 and "executed_test_stats" not in json.dumps(man2), str(list(e2)))
    check("B1 strategy OFF -> the manifest key list is the pre-EXEC-1B one",
          list(e2) == ["dataset_id", "category", "rank_source", "sha", "last_modified", "status",
                       "records_saved", "quarantined", "duplicates_skipped", "rows_scanned",
                       "license", "updated_at", "test_payload_census"], str(list(e2)))

    # ---------------- B7: the strategy verdict does not change the record bytes
    recs_off = staged_records(tmp2)
    same = ({k: v for k, v in recs_off[0].items() if k != "harvested_at"}
            == {k: v for k, v in recs[0].items() if k != "harvested_at"})
    # harvested_at is a wall-clock stamp present in every record of every
    # run (pre-existing, not strategy-shaped): compare the surface sha over
    # the record with that one volatile stamp normalized out.
    def _sha_no_stamp(rec):
        return gh._record_surface_sha({k: v for k, v in rec.items() if k != "harvested_at"})

    sha_ast = _sha_no_stamp(recs_off[0])
    sha_io = _sha_no_stamp(recs[0])
    check("B7 the SAME record's bytes + surface sha are identical under "
          "python_ast and io_exec (the strategy verdict changes no record)",
          len(recs_off) == 1 and same and sha_ast == sha_io,
          "io_exec sha=%s ast sha=%s same_fields=%s" % (sha_io[:12], sha_ast[:12], same))

    # ---------------- INFORMATIONAL ONLY
    db = gh.HarvesterStateDB(str(tmp / "state.db"))
    row = db.dataset_row("org/io", "python")
    check("B6 INFORMATIONAL ONLY: the status is one of the existing 11",
          row["status"] in gh._KNOWN_STATUS_CODES, "%s (%d codes)" % (row["status"], len(gh._KNOWN_STATUS_CODES)))
    check("B6 the re-eligibility matrix is the untouched per-status one "
          "(HARVESTED terminal for the same version, re-eligible after a bump)",
          row["status"] == "HARVESTED"
          and db.needs_harvest("org/io", "python", "sha3", "2026-03-01") is False
          and db.needs_harvest("org/io", "python", "sha9", "2026-09-01") is True,
          "status=%s same_version=%s bumped=%s"
          % (row["status"],
             db.needs_harvest("org/io", "python", "sha3", "2026-03-01"),
             db.needs_harvest("org/io", "python", "sha9", "2026-09-01")))
    db.close()

    shutil.rmtree(tmp, ignore_errors=True)
    shutil.rmtree(tmp2, ignore_errors=True)
    print("\n================ SUMMARY ================")
    bad = [r for r in RESULTS if not r[1]]
    print("%d checks, %d PASS, %d FAIL" % (len(RESULTS), len(RESULTS) - len(bad), len(bad)))
    for n, _o, d in bad:
        print("  FAIL:", n, "|", d)
    outp = REPO / "qa_qc" / "reports" / "exec1b_qa_e2e.json"
    outp.write_text(json.dumps([{"name": n, "pass": o, "detail": d} for n, o, d in RESULTS],
                                indent=2, ensure_ascii=False), encoding="utf-8", newline="\n")
    print("wrote %s" % outp)


if __name__ == "__main__":
    main()
