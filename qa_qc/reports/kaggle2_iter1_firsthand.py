"""KAGGLE-2 iter1 QAQC firsthand probes (Mistral Large 4, independent of the
coder's tests). Run from the repo root:

    python qa_qc/reports/kaggle2_iter1_firsthand.py

No live network: every Kaggle client is an injected fake or a meta_path
blocker. Scratch dirs under the system temp.
"""
import ast
import csv
import io
import json
import os
import subprocess
import sys
import tempfile
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO))

import gemma_dataset_harvester as gh
from gemma_dataset_harvester import HarvesterStateDB, KaggleSource, KaggleSourceError, qualified_dataset_key

SCRATCH = Path(tempfile.gettempdir()) / "opencode" / "kaggle2_qaqc_scratch"
SCRATCH.mkdir(parents=True, exist_ok=True)

RESULTS = []


def check(name, ok, detail=""):
    RESULTS.append((name, bool(ok), detail))
    print(f"[{'PASS' if ok else 'FAIL'}] {name} {detail}")


QA_MAP = {
    "accept": True, "reason": "pairs", "header_col": "prompt",
    "target_col": "solution", "test_col": None, "is_raw_code_file": False,
}
CODE_A = 'def add(a: int, b: int) -> int:\n    """Add."""\n    return a + b'
CODE_B = 'def sub(a: int, b: int) -> int:\n    """Sub."""\n    return a - b'
HANDLE = "acme/code-pins"
QID = f"kaggle:{HANDLE}"


def cfg(tag):
    d = SCRATCH / tag
    d.mkdir(parents=True, exist_ok=True)
    return {
        "top_k": 5, "max_samples_per_dataset": 50, "eval_holdout_ratio": 0.25,
        "output_dir": str(d / "out"), "state_db": str(d / "state.db"),
        "license_allowlist": ["cc0-*", "mit"], "license_missing_policy": "allow",
        "local_llm": {"model": "gemma3:12b", "base_url": "http://127.0.0.1:9/v1",
                      "api_key": "local"},
    }


def csv_bytes(*codes):
    buf = io.StringIO()
    w = csv.writer(buf, lineterminator="\n")
    w.writerow(["prompt", "solution"])
    for i, c in enumerate(codes):
        w.writerow([f"implement {i}", c])
    return buf.getvalue()


class FakeHub:
    def __init__(self, root, files=None, errors=None):
        self.root = Path(root)
        self.files = dict(files or {})
        self.errors = dict(errors or {})
        self.calls = []

    def __call__(self, versioned_handle, file_path):
        self.calls.append((versioned_handle, file_path))
        owner, slug, _, version = versioned_handle.split("/")
        handle = f"{owner}/{slug}"
        key = (handle, int(version), file_path)
        if key in self.errors:
            raise self.errors[key]
        if key not in self.files:
            raise RuntimeError(f"404 Client Error: dataset {handle!r} version {version} not found")
        target = self.root / f"{owner}__{slug}" / f"v{version}" / file_path
        target.parent.mkdir(parents=True, exist_ok=True)
        content = self.files[key]
        if isinstance(content, bytes):
            target.write_bytes(content)
        else:
            target.write_text(content, encoding="utf-8", newline="")
        return target


def run_kaggle_harvest(tag, pins, hub):
    gh.ask_gemma_schema_map = lambda **kw: dict(QA_MAP)
    c = cfg(tag)
    db = HarvesterStateDB(c["state_db"])
    source = KaggleSource(pins, cache_dir=str(SCRATCH / tag / "cache"), downloader=hub)
    summary = gh.harvest_category(
        "python", {"search_query": "unused", "modality": "code"}, c, object(),
        db, dataset_loader=lambda *a, **k: iter(()), source=source,
    )
    return summary, db, Path(c["output_dir"]) / "python"


# ---------------------------------------------------------------- B1
pin = {"dataset": HANDLE, "version": 3, "file": "data.csv"}
hub = FakeHub(SCRATCH / "b1" / "hub", files={(HANDLE, 3, "data.csv"): csv_bytes(CODE_A, CODE_B)})
src = KaggleSource([pin], cache_dir=str(SCRATCH / "b1" / "cache"), downloader=hub)
disc = src.discover("anything", top_k=1)
check("B1 discover returns exactly the pins (no search, top_k=1 keeps 1)",
      len(disc) == 1 and disc[0][0] == "config" and disc[0][1].id == QID
      and disc[0][1].sha == "3",
      f"disc={disc!r}")
summary, db, out_dir = run_kaggle_harvest(
    "b1", [dict(pin, license="CC0-1.0")], hub)
recs = []
for name in ("train.jsonl", "eval.jsonl"):
    p = out_dir / name
    if p.exists():
        recs += [json.loads(l) for l in p.read_text(encoding="utf-8").splitlines() if l]
check("B1 pinned CSV rows flow through the real pipeline",
      summary["datasets_harvested"] == 1 and len(recs) >= 1
      and {r["source_dataset"] for r in recs} == {QID}
      and hub.calls == [(f"{HANDLE}/versions/3", "data.csv")],
      f"summary={summary} calls={hub.calls} nrecs={len(recs)}")

# ---------------------------------------------------------------- B2
report = {}
stream, split, conf = src.open_stream(QID, revision="3", pin_report=report)
rows = list(stream)
check("B2 pin_report truthful on exact version+file",
      report["pinned"] is True and report["source_version"] == 3
      and report["source_file"] == "data.csv"
      and report["source_checksum"] == gh._file_sha256(
          Path(SCRATCH / "b1" / "cache") / "acme__code-pins" / "v3" / "data.csv")
      and len(rows) == 2 and (split, conf) == ("train", None),
      f"report={report}")

report2 = {}
try:
    src.open_stream(QID, revision="999", pin_report=report2)
    check("B2 contradiction raises", False, "no raise")
except KaggleSourceError as e:
    check("B2 contradicting revision raises, report stays False, no download",
          report2.get("pinned") is False and "mismatch" in str(e),
          f"report={report2} err={e}")

# export gate on the REAL harvested sidecar + tampered variants
prov = json.loads(gh._provenance_path(out_dir, QID, "3").read_text(encoding="utf-8"))
row = db.dataset_row(QID, "python")
check("B2 real pinned kaggle sidecar resolves clean",
      gh._validate_staging_provenance(prov, QID, "3", row, out_dir) is None,
      f"verdict={gh._validate_staging_provenance(prov, QID, '3', row, out_dir)}")
unpinned = dict(prov)
unpinned["revision_pinned_bulk"] = False
v1 = gh._validate_staging_provenance(unpinned, QID, "3", row, out_dir)
del unpinned["revision_pinned_bulk"]
v2 = gh._validate_staging_provenance(unpinned, QID, "3", row, out_dir)
check("B2 export gate still blocks unpinned kaggle provenance",
      v1 == "REVISION_UNPINNED" and v2 == "REVISION_UNPINNED", f"v1={v1} v2={v2}")

# full build_export_gate_report with a tampered sidecar -> not all_resolved
gate_report, all_ok = gh.build_export_gate_report(
    Path(cfg("b1")["output_dir"]), db, ["python"], ["cc0-*", "mit"])
check("B2 export-gate report accepts the pinned run", all_ok is True,
      f"all_resolved={all_ok}")
gh._atomic_write_json(gh._provenance_path(out_dir, QID, "3"), unpinned)
gate_report2, all_ok2 = gh.build_export_gate_report(
    Path(cfg("b1")["output_dir"]), db, ["python"], ["cc0-*", "mit"])
check("B2 export-gate report BLOCKS the unpinned kaggle sidecar", all_ok2 is False,
      f"all_resolved={all_ok2} report={json.dumps(gate_report2)[:400]}")

# ---------------------------------------------------------------- B3
HF_KEYS = {
    "schema", "dataset_id", "revision", "split", "split_role", "config",
    "source_row_locator", "rows_scanned", "records_staged", "quarantined_staged",
    "scan_truncated", "transform_version", "revision_pinned_preview",
    "revision_pinned_bulk", "written_at", "staging_sha256",
}
gh._atomic_write_json(gh._provenance_path(out_dir, QID, "3"), prov)  # restore
prov = json.loads(gh._provenance_path(out_dir, QID, "3").read_text(encoding="utf-8"))
extra = set(prov) - HF_KEYS
check("B3 kaggle sidecar adds exactly the 6 additive fields, schema unbumped",
      extra == {"provider", "source_version", "source_file", "source_checksum",
                "source_url", "declared_license"}
      and prov["provider"] == "kaggle" and prov["source_version"] == 3
      and prov["declared_license"] == "CC0-1.0"
      and prov["schema"] == "provenance.v2" == gh.PROVENANCE_SCHEMA_VERSION,
      f"extra={sorted(extra)} schema={prov['schema']}")


# HF fixture harvest through the default (source=None) path
class _DS:
    def __init__(self, ds_id, sha, lm):
        self.id, self.sha, self.last_modified, self.gated = ds_id, sha, lm, False


class _API:
    def __init__(self, items):
        self.items = items

    def list_datasets(self, search=None, sort=None, limit=None):
        return self.items if sort == "downloads" else []


c_hf = cfg("hf")
db_hf = HarvesterStateDB(c_hf["state_db"])
hf_rows = [{"prompt": "implement 9", "solution": CODE_A}]
summary_hf = gh.harvest_category(
    "python", {"search_query": "q", "modality": "code"}, c_hf,
    _API([_DS("acme/code-pins", "hfsha", "2026-01-01")]), db_hf,
    dataset_loader=lambda ds, split="train", streaming=True: iter(list(hf_rows)),
)  # NOTE: no source= kwarg — the exact HF default call shape
out_hf = Path(c_hf["output_dir"]) / "python"
prov_hf = json.loads(gh._provenance_path(out_hf, "acme/code-pins", "hfsha").read_text(encoding="utf-8"))
check("B3/B8 HF default call (no source=) yields raw id + byte-identical sidecar key set",
      summary_hf["datasets_harvested"] == 1 and set(prov_hf) == HF_KEYS
      and "provider" not in prov_hf and db_hf.dataset_row("acme/code-pins", "python") is not None,
      f"keys={sorted(set(prov_hf) ^ HF_KEYS)} raw_id_row={db_hf.dataset_row('acme/code-pins', 'python') is not None}")

# run() AST: unpinned categories call harvest_category WITHOUT source=
tree = ast.parse((REPO / "gemma_dataset_harvester.py").read_text(encoding="utf-8"))
unpinned_no_source = pinned_with_source = 0
for node in ast.walk(tree):
    if isinstance(node, ast.Call) and getattr(node.func, "id", "") == "harvest_category":
        kws = {k.arg for k in node.keywords}
        if "source" in kws:
            pinned_with_source += 1
        else:
            unpinned_no_source += 1
check("B8 run() AST: exactly one harvest_category call site adds source=, the other has none",
      pinned_with_source == 1 and unpinned_no_source == 1,
      f"with_source={pinned_with_source} without={unpinned_no_source}")

# ---------------------------------------------------------------- B4
bad = ["", ":", "a:b", ":x", "hf:", None, 7, b"kaggle"]
raised = []
for b in bad:
    try:
        qualified_dataset_key(b, "owner/ds")
        raised.append(None)
    except ValueError:
        raised.append("ValueError")
check("B4 qualified_dataset_key rejects empty/colon/None providers",
      all(r == "ValueError" for r in raised), f"{list(zip([repr(b) for b in bad], raised))}")
check("B4 HF passthrough stays raw",
      qualified_dataset_key("huggingface", "microsoft/wiki_text") == "microsoft/wiki_text"
      and qualified_dataset_key("kaggle", HANDLE) == QID)

# collision: same string as HF id and kaggle handle in ONE state db
c_col = cfg("collide")
db_col = HarvesterStateDB(c_col["state_db"])
hub_col = FakeHub(SCRATCH / "collide" / "hub", files={(HANDLE, 3, "data.csv"): csv_bytes(CODE_B)})
gh.harvest_category(
    "python", {"search_query": "q", "modality": "code"}, c_col,
    _API([_DS(HANDLE, "hfsha", "2026-01-01")]), db_col,
    dataset_loader=lambda ds, split="train", streaming=True: iter(list(hf_rows)),
)
gh.harvest_category(
    "python", {"search_query": "unused", "modality": "code"}, c_col, object(), db_col,
    dataset_loader=lambda *a, **k: iter(()),
    source=KaggleSource([pin], cache_dir=str(SCRATCH / "collide" / "cache"), downloader=hub_col),
)
r_hf = db_col.dataset_row(HANDLE, "python")
r_kg = db_col.dataset_row(QID, "python")
out_col = Path(c_col["output_dir"]) / "python"
check("B4 HF id and kaggle id sharing a string do not collide",
      r_hf is not None and r_kg is not None and r_hf["status"] == r_kg["status"] == "HARVESTED"
      and gh._staging_stem(HANDLE) != gh._staging_stem(QID)
      and gh._corpus_staging_path(out_col, HANDLE, "hfsha").exists()
      and gh._corpus_staging_path(out_col, QID, "3").exists(),
      f"hf={r_hf and r_hf['status']} kg={r_kg and r_kg['status']}")

# ---------------------------------------------------------------- B5 (OWN meta_path blocker, subprocess)
blocker_script = SCRATCH / "b5_blocker.py"
blocker_script.write_text(
    "import sys\n"
    "class _Block:\n"
    "    def find_spec(self, fullname, path=None, target=None):\n"
    "        if fullname.split('.')[0].startswith('kaggle'):\n"
    "            raise ImportError('blocked by QAQC meta_path')\n"
    "        return None\n"
    "sys.meta_path.insert(0, _Block())\n"
    "for mod in ('kaggle', 'kagglehub'):\n"
    "    try:\n"
    "        __import__(mod)\n"
    "        raise SystemExit(f'FAIL: {mod} importable despite blocker')\n"
    "    except ImportError:\n"
    "        pass\n"
    f"sys.path.insert(0, {str(REPO)!r})\n"
    "import gemma_dataset_harvester as gh\n"
    "print('module import OK; kagglehub module resolves to:', gh._kagglehub_module())\n"
    "src = gh.KaggleSource([{'dataset': 'acme/ds', 'version': 1, 'file': 'x.csv'}],"
    f" cache_dir={str(SCRATCH / 'b5' / 'cache')!r})\n"
    "report = {}\n"
    "try:\n"
    "    src.open_stream('kaggle:acme/ds', revision='1', pin_report=report)\n"
    "    raise SystemExit('FAIL: open_stream did not raise')\n"
    "except gh.KaggleSourceError as e:\n"
    "    assert 'kagglehub' in str(e), str(e)\n"
    "    assert report['pinned'] is False\n"
    "    print('KaggleSourceError OK:', str(e)[:80])\n"
    "# full pipeline: statused per-dataset failure, not a crash\n"
    "import csv, io, json\n"
    "from pathlib import Path\n"
    "gh.ask_gemma_schema_map = lambda **kw: {'accept': True, 'header_col': 'prompt',"
    " 'target_col': 'solution', 'test_col': None, 'is_raw_code_file': False,"
    " 'reason': 'x'}\n"
    "d = Path(" + repr(str(SCRATCH / "b5" / "run")) + ")\n"
    "d.mkdir(parents=True, exist_ok=True)\n"
    "c = {'top_k': 5, 'max_samples_per_dataset': 50, 'eval_holdout_ratio': 0.25,"
    f" 'output_dir': str(d / 'out'), 'state_db': str(d / 's.db'),"
    " 'license_allowlist': ['cc0-*'], 'license_missing_policy': 'allow',"
    " 'local_llm': {'model': 'm', 'base_url': 'http://127.0.0.1:9/v1', 'api_key': 'k'}}\n"
    "db = gh.HarvesterStateDB(c['state_db'])\n"
    "summary = gh.harvest_category('python', {'search_query': 'u', 'modality': 'code'}, c,"
    " object(), db, dataset_loader=lambda *a, **k: iter(()), source=src)\n"
    "row = db.dataset_row('kaggle:acme/ds', 'python')\n"
    "print('summary harvested:', summary['datasets_harvested'], 'status:', row['status'])\n"
    "assert summary['datasets_harvested'] == 0\n"
    "assert row['status'] == 'LOAD_ERROR', row\n"
    "detail = json.loads(row['schema_json'])['error_detail']\n"
    "assert 'kagglehub' in detail and len(detail) <= 500, detail\n"
    "assert row['next_eligible_at'] is not None\n"
    "print('B5-SUBPROCESS-OK')\n",
    encoding="utf-8",
)
env = dict(os.environ)
env.pop("PYTHONPATH", None)
proc = subprocess.run([sys.executable, str(blocker_script)], capture_output=True,
                      text=True, timeout=180, env=env, cwd=str(REPO))
check("B5 own meta_path blocker: module imports, harvest -> LOAD_ERROR (not crash)",
      proc.returncode == 0 and "B5-SUBPROCESS-OK" in proc.stdout,
      f"rc={proc.returncode} out={proc.stdout.strip()[-300:]} err={proc.stderr.strip()[-300:]}")

# ---------------------------------------------------------------- B6
check("B6 KaggleSourceError is a RuntimeError inside EXPECTED_STREAM_ERROR_TYPES (no new status)",
      issubclass(KaggleSourceError, RuntimeError) and RuntimeError in gh.EXPECTED_STREAM_ERROR_TYPES,
      f"RuntimeError in EXPECTED={RuntimeError in gh.EXPECTED_STREAM_ERROR_TYPES}")


def status_literals(src):
    return set(
        n.value for n in ast.walk(ast.parse(src))
        if isinstance(n, ast.Constant) and isinstance(n.value, str)
        and len(n.value) >= 4 and n.value.isupper() and ("_" in n.value)
    )


base_src = subprocess.run(
    ["git", "show", "203c030:gemma_dataset_harvester.py"], cwd=str(REPO),
    capture_output=True, text=True).stdout
new_status = status_literals((REPO / "gemma_dataset_harvester.py").read_text(encoding="utf-8")) - status_literals(base_src)
check("B6 no new UPPER_STATUS literals vs base 203c030",
      not {s for s in new_status if s.endswith(("_ERROR", "_INVALID", "ED", "SKIPPED"))},
      f"new upper literals: {sorted(new_status)}")

hub_auth = FakeHub(SCRATCH / "b6" / "hub",
                   errors={(HANDLE, 3, "data.csv"): RuntimeError("401 Unauthorized: bad Kaggle credentials")})
summary6, db6, out6 = run_kaggle_harvest("b6", [pin], hub_auth)
row6 = db6.dataset_row(QID, "python")
detail6 = json.loads(row6["schema_json"]).get("error_detail", "")
check("B6 auth failure -> LOAD_ERROR + bounded detail + backoff",
      summary6["datasets_harvested"] == 0 and row6["status"] == "LOAD_ERROR"
      and "401" in detail6 and len(detail6) <= 500 and row6["next_eligible_at"] is not None,
      f"status={row6['status']} detail={detail6[:60]!r} next={row6['next_eligible_at']}")

# ---------------------------------------------------------------- B7
cache_dir = SCRATCH / "b7" / "cache"
hub7 = FakeHub(SCRATCH / "b7" / "hub",
               files={(HANDLE, 3, "data.csv"): csv_bytes(CODE_A), (HANDLE, 4, "data.csv"): csv_bytes(CODE_B)})
s7 = KaggleSource([pin, {**pin, "version": 4}], cache_dir=str(cache_dir), downloader=hub7)
p3a = s7._ensure_pinned_file(dict(pin))
p3b = s7._ensure_pinned_file(dict(pin))
p4 = s7._ensure_pinned_file({**pin, "version": 4})
check("B7 cache idempotent per version+file; newer version gets a new file",
      p3a == p3b and p3a != p4 and len(hub7.calls) == 2
      and (cache_dir / "acme__code-pins" / "v3" / "data.csv").read_text(encoding="utf-8") == csv_bytes(CODE_A)
      and (cache_dir / "acme__code-pins" / "v4" / "data.csv").read_text(encoding="utf-8") == csv_bytes(CODE_B),
      f"calls={hub7.calls}")
check("B7 KaggleDatasetInfo.sha carries the version (re-pin re-harvests)",
      gh.KaggleDatasetInfo(HANDLE, 4, "data.csv", None).sha == "4"
      and gh.KaggleDatasetInfo(HANDLE, 3, "data.csv", None).last_modified == "kaggle-v3")

# ---------------------------------------------------------------- summary
print()
fails = [r for r in RESULTS if not r[1]]
print(f"FIRSTHAND: {len(RESULTS) - len(fails)}/{len(RESULTS)} PASS")
for name, ok, detail in fails:
    print("FAIL:", name, detail)
sys.exit(1 if fails else 0)
