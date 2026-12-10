"""KAGGLE-2 iter1 QAQC firsthand probe — Mistral Large 4 (independent of coder).

Runs against the repo tree, no network: the kagglehub client is either a
recording fake or hard-blocked via our OWN sys.meta_path finder.

Covers: B1 (pinned read through the real pipeline), B2 (pin truthfulness +
export gate on unpinned Kaggle provenance), B3 (sidecar key sets, HF vs
base-203c030 payload), B4 (qualified_dataset_key validation + state
namespacing), B5 (own meta_path blocker: import + statused failure),
B6 (auth failure -> LOAD_ERROR family, taxonomy frozen at 11), B7 (bounded
cache idempotency + version isolation).
"""
import ast
import csv
import io
import json
import subprocess
import sys
import tempfile
from pathlib import Path
from typing import Any, Dict, List, Tuple

REPO = Path(r"C:\Git\Dataset Harvester")
sys.path.insert(0, str(REPO))

import gemma_dataset_harvester as gh  # noqa: E402
from gemma_dataset_harvester import (  # noqa: E402
    HarvesterStateDB,
    KaggleSource,
    KaggleSourceError,
    qualified_dataset_key,
)

HANDLE = "acme/code-pins"
QUALIFIED_ID = f"kaggle:{HANDLE}"
CODE_A = 'def add(a: int, b: int) -> int:\n    """Add."""\n    return a + b'
CODE_B = 'def sub(a: int, b: int) -> int:\n    """Sub."""\n    return a - b'
QA_MAP = {
    "accept": True, "reason": "pairs", "header_col": "prompt",
    "target_col": "solution", "test_col": None, "is_raw_code_file": False,
}

RESULTS: List[Tuple[str, str, str]] = []


def record(item: str, verdict: str, detail: str) -> None:
    RESULTS.append((item, verdict, detail))
    print(f"[{verdict}] {item}: {detail}")


def cfg(root: Path, tag: str) -> Dict[str, Any]:
    return {
        "top_k": 5, "max_samples_per_dataset": 50, "eval_holdout_ratio": 0.25,
        "output_dir": str(root / f"out-{tag}"), "state_db": str(root / f"st-{tag}.db"),
        "license_allowlist": ["cc0-*", "mit"], "license_missing_policy": "allow",
        "local_llm": {"model": "gemma3:12b", "base_url": "http://127.0.0.1:9/v1",
                      "api_key": "local"},
    }


def csv_bytes(*codes: str) -> str:
    buf = io.StringIO()
    w = csv.writer(buf, lineterminator="\n")
    w.writerow(["prompt", "solution"])
    for i, c in enumerate(codes):
        w.writerow([f"implement {i}", c])
    return buf.getvalue()


class FakeHub:
    def __init__(self, root: Path, files=None, errors=None):
        self.root = Path(root)
        self.files = dict(files or {})
        self.errors = dict(errors or {})
        self.calls: List[Tuple[str, str]] = []

    def __call__(self, versioned_handle: str, file_path: str) -> Path:
        self.calls.append((versioned_handle, file_path))
        owner, slug, _, version = versioned_handle.split("/")
        handle = f"{owner}/{slug}"
        key = (handle, int(version), file_path)
        if key in self.errors:
            raise self.errors[key]
        if key not in self.files:
            raise RuntimeError(f"404 not found {handle} v{version}")
        target = self.root / f"{owner}__{slug}" / f"v{version}" / file_path
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(self.files[key], encoding="utf-8", newline="")
        return target


def run_kaggle_harvest(root: Path, tag: str, pins, hub, category="python"):
    gh.ask_gemma_schema_map = lambda **kwargs: dict(QA_MAP)
    db = HarvesterStateDB(str(root / f"st-{tag}.db"))
    c = cfg(root, tag)
    source = KaggleSource(pins, cache_dir=str(root / f"cache-{tag}"), downloader=hub)
    summary = gh.harvest_category(
        category, {"search_query": "unused", "modality": "code"}, c,
        object(), db, dataset_loader=lambda *a, **k: iter(()), source=source,
    )
    return summary, db, Path(c["output_dir"]) / category


def sidecar(out_dir: Path, ds_id: str, sha: str) -> Dict[str, Any]:
    p = gh._provenance_path(out_dir, ds_id, sha)
    assert p.exists(), f"missing sidecar {p}"
    return json.loads(p.read_text(encoding="utf-8"))


# ---------------------------------------------------------------- B1/B2/B3/B4/B6/B7 in-process
root = Path(tempfile.mkdtemp(prefix="k2qa_inproc_", dir=r"C:\Users\jmc53\AppData\Local\Temp\opencode"))

# B1: pinned read through the real pipeline
hub = FakeHub(root / "hub", files={(HANDLE, 3, "data.csv"): csv_bytes(CODE_A, CODE_B)})
summary, db, out_dir = run_kaggle_harvest(
    root, "b1", [{"dataset": HANDLE, "version": 3, "file": "data.csv", "license": "CC0-1.0"}], hub)
recs = []
for name in ("train.jsonl", "eval.jsonl"):
    p = out_dir / name
    if p.exists():
        recs += [json.loads(l) for l in p.read_text(encoding="utf-8").splitlines() if l]
row = db.dataset_row(QUALIFIED_ID, "python")
record("B1 pinned read", "PASS" if (summary["datasets_harvested"] == 1 and len(recs) == 2
       and row and row["status"] == "HARVESTED") else "FAIL",
       f"harvested={summary['datasets_harvested']} records={len(recs)} status={row['status'] if row else None} "
       f"state_id={QUALIFIED_ID!r} download_calls={hub.calls}")

# B2: pin truthfulness at open_stream level
hub2 = FakeHub(root / "hub2", files={(HANDLE, 3, "data.csv"): csv_bytes(CODE_A)})
src = KaggleSource([{"dataset": HANDLE, "version": 3, "file": "data.csv"}],
                   cache_dir=str(root / "c2"), downloader=hub2)
rep: Dict[str, Any] = {}
stream, split_used, cfg_used = src.open_stream(QUALIFIED_ID, revision="3", pin_report=rep)
rows = list(stream)
ok_true = rep["pinned"] is True and rep["source_version"] == 3 and rep["source_file"] == "data.csv" \
    and rep["source_url"].endswith(f"{HANDLE}/versions/3") and len(rep["source_checksum"]) == 64
record("B2 pin_report True on exact pin", "PASS" if ok_true else "FAIL", f"report={ {k: rep.get(k) for k in ('pinned','source_version','source_file','source_url')} } rows={len(rows)} split={split_used} config={cfg_used}")
rep2: Dict[str, Any] = {}
try:
    src.open_stream(QUALIFIED_ID, revision="999", pin_report=rep2)
    record("B2 contradicted revision raises", "FAIL", "no exception raised")
except KaggleSourceError as exc:
    record("B2 contradicted revision raises", "PASS" if (rep2["pinned"] is False and not hub2.calls[1:]) else "FAIL",
           f"raised KaggleSourceError({str(exc)[:80]!r}) pinned={rep2['pinned']} extra_calls={hub2.calls[1:]}")
rep3: Dict[str, Any] = {}
try:
    src.open_stream("kaggle:other/ds", pin_report=rep3)
    record("B2 unknown id raises unpinned", "FAIL", "no exception")
except KaggleSourceError as exc:
    record("B2 unknown id raises unpinned", "PASS" if rep3["pinned"] is False else "FAIL",
           f"raised, pinned={rep3['pinned']}")

# B2: export gate on unpinned Kaggle provenance (real sidecar, then tampered)
prov = sidecar(out_dir, QUALIFIED_ID, "3")
v_ok = gh._validate_staging_provenance(prov, QUALIFIED_ID, "3", row, out_dir)
tampered = dict(prov)
tampered["revision_pinned_bulk"] = False
v_bad = gh._validate_staging_provenance(tampered, QUALIFIED_ID, "3", row, out_dir)
report_gate, all_resolved = gh.build_export_gate_report(out_dir.parent, db, ["python"], ["cc0-*"])
vf = report_gate["categories"]["python"]["view_failures"]
record("B2 export gate", "PASS" if (v_ok is None and v_bad == "REVISION_UNPINNED") else "FAIL",
       f"real sidecar verdict={v_ok!r}; revision_pinned_bulk=False verdict={v_bad!r}; "
       f"gate view_failures={vf} contributors={json.dumps(report_gate['categories']['python']['contributors'], default=str)[:400]}")

# B3: sidecar key sets; Kaggle +6 additive, schema unbumped; HF == base payload
kaggle_keys = set(prov)
base_src = Path(r"C:\Users\jmc53\AppData\Local\Temp\opencode\k2_base_gh.py").read_text(encoding="utf-8")
base_tree = ast.parse(base_src)
base_payload_keys = None
for node in ast.walk(base_tree):
    if isinstance(node, ast.FunctionDef) and node.name == "_write_staging_provenance":
        for sub in ast.walk(node):
            tgt = None
            if isinstance(sub, ast.Assign) and isinstance(sub.targets[0], ast.Name):
                tgt = sub.targets[0]
            elif isinstance(sub, ast.AnnAssign) and isinstance(sub.target, ast.Name):
                tgt = sub.target
            if tgt is not None and tgt.id == "payload" and isinstance(sub.value, ast.Dict):
                base_payload_keys = {k.value for k in sub.value.keys if isinstance(k, ast.Constant)}
        # subscript writes: payload["staging_sha256"] = ... / payload["probe_error"] = ...
        for sub in ast.walk(node):
            if isinstance(sub, ast.Assign) and isinstance(sub.targets[0], ast.Subscript) \
                    and isinstance(sub.targets[0].value, ast.Name) \
                    and sub.targets[0].value.id == "payload" \
                    and isinstance(sub.targets[0].slice, ast.Constant):
                if base_payload_keys is None:
                    base_payload_keys = set()
                base_payload_keys.add(sub.targets[0].slice.value)
if base_payload_keys is not None:
    base_payload_keys.discard("probe_error")  # conditional write; absent in these fixtures
additive = {"provider", "source_version", "source_file", "source_checksum", "source_url", "declared_license"}
ok_b3 = (kaggle_keys == base_payload_keys | additive
         and prov["schema"] == gh.PROVENANCE_SCHEMA_VERSION == "provenance.v2"
         and prov["provider"] == "kaggle" and prov["source_version"] == 3
         and prov["source_file"] == "data.csv" and prov["declared_license"] == "CC0-1.0"
         and prov["source_checksum"] == gh._file_sha256(root / "cache-b1" / "acme__code-pins" / "v3" / "data.csv"))
record("B3 kaggle sidecar +6 additive, schema unbumped", "PASS" if ok_b3 else "FAIL",
       f"base_keys={sorted(base_payload_keys)} kaggle_keys={sorted(kaggle_keys)} "
       f"extra={sorted(kaggle_keys - base_payload_keys)} schema={prov['schema']}")

# HF sidecar in the SAME tree: build the KAGGLE-1 HF fixture harvest
class _DS:
    def __init__(self, ds_id, sha, lm):
        self.id, self.sha, self.last_modified, self.gated = ds_id, sha, lm, False

class _API:
    def __init__(self, items): self.items = items
    def list_datasets(self, search=None, sort=None, limit=None):
        return self.items if sort == "downloads" else []

hf_rows = [{"prompt": "implement 0", "solution": CODE_A}, {"prompt": "implement 1", "solution": CODE_B}]
db2 = HarvesterStateDB(str(root / "st-hf.db"))
c2 = cfg(root, "hf")
gh.ask_gemma_schema_map = lambda **kwargs: dict(QA_MAP)
summary_hf = gh.harvest_category(
    "python", {"search_query": "q", "modality": "code"}, c2,
    _API([_DS("hf-org/hf_ds", "hfsha1", "2026-01-01")]), db2,
    dataset_loader=lambda ds, split="train", streaming=True: iter(list(hf_rows)),
)
hf_out = Path(c2["output_dir"]) / "python"
hf_prov = sidecar(hf_out, "hf-org/hf_ds", "hfsha1")
ok_hf = set(hf_prov) == base_payload_keys and "provider" not in hf_prov and summary_hf["datasets_harvested"] == 1
record("B3 HF sidecar key set == base-203c030 payload (no new keys)", "PASS" if ok_hf else "FAIL",
       f"hf_keys={sorted(hf_prov)} == base? {set(hf_prov) == base_payload_keys}; harvested={summary_hf['datasets_harvested']}")

# B4: qualified_dataset_key validation + HF passthrough + state namespacing
raised = []
for bad in ("", ":", "a:b", None, 5):
    try:
        qualified_dataset_key(bad, "x/y")
        raised.append((bad, "NO-RAISE"))
    except ValueError:
        raised.append((bad, "ValueError"))
passthrough = qualified_dataset_key("huggingface", HANDLE)
state_has_raw = db.dataset_row(HANDLE, "python") is not None
ok_b4 = all(v == "ValueError" for _, v in raised) and passthrough == HANDLE and not state_has_raw
record("B4 qualified_dataset_key validation + HF raw passthrough + state namespace",
       "PASS" if ok_b4 else "FAIL",
       f"raises={raised} hf_passthrough={passthrough!r} raw_id_in_kaggle_state={state_has_raw} "
       f"(kaggle row present: {db.dataset_row(QUALIFIED_ID, 'python') is not None})")

# B6: auth failure -> LOAD_ERROR family, taxonomy frozen
hub_auth = FakeHub(root / "hub_auth", errors={(HANDLE, 3, "data.csv"): RuntimeError("401 Client Error: Unauthorized")})
summary_a, db_a, out_a = run_kaggle_harvest(
    root, "auth", [{"dataset": HANDLE, "version": 3, "file": "data.csv"}], hub_auth)
row_a = db_a.dataset_row(QUALIFIED_ID, "python")
base_status_codes = None
bt = ast.parse(base_src)
for node in ast.walk(bt):
    if isinstance(node, ast.Assign) and isinstance(node.targets[0], ast.Name) \
            and node.targets[0].id == "_KNOWN_STATUS_CODES":
        base_status_codes = None  # computed; compare textual tuple instead
term_base = [n for n in ast.walk(bt) if isinstance(n, ast.Assign)
             and isinstance(n.targets[0], ast.Name) and n.targets[0].id in
             ("TERMINAL_STATUSES", "ZERO_YIELD_STATUSES", "TRANSIENT_ERROR_STATUSES")]
base_tax = {t.targets[0].id: [e.value for e in t.value.elts] for t in term_base}
cur_tax = {"TERMINAL_STATUSES": list(gh.TERMINAL_STATUSES), "ZERO_YIELD_STATUSES": list(gh.ZERO_YIELD_STATUSES),
           "TRANSIENT_ERROR_STATUSES": list(gh.TRANSIENT_ERROR_STATUSES)}
status = row_a["status"] if row_a else None
sj = json.loads(row_a["schema_json"]) if row_a else {}
ok_b6 = (status == "LOAD_ERROR" and "401" in str(sj.get("error_detail", ""))
         and row_a.get("attempts") == 1 and row_a.get("next_eligible_at")
         and base_tax == cur_tax and len(gh._KNOWN_STATUS_CODES) == 11)
record("B6 auth failure -> LOAD_ERROR + backoff; taxonomy frozen", "PASS" if ok_b6 else "FAIL",
       f"status={status!r} attempts={row_a.get('attempts') if row_a else None} "
       f"next_eligible_at={row_a.get('next_eligible_at') if row_a else None} "
       f"error_detail={str(sj.get('error_detail'))[:60]!r} taxonomy_same={base_tax == cur_tax} "
       f"n_statuses={len(gh._KNOWN_STATUS_CODES)}")

# B7: bounded cache — idempotent same version, newer version isolated
calls: List[Tuple[str, str]] = []
def counting_dl(handle: str, file: str) -> Path:
    calls.append((handle, file))
    owner, slug, _, ver = handle.split("/")
    p = root / "dl" / f"{owner}__{slug}" / f"v{ver}" / file
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(csv_bytes(CODE_A if ver == "3" else CODE_B), encoding="utf-8", newline="")
    return p
s1 = KaggleSource([{"dataset": HANDLE, "version": 3, "file": "data.csv"}],
                  cache_dir=str(root / "cache-b7"), downloader=counting_dl)
s2 = KaggleSource([{"dataset": HANDLE, "version": 3, "file": "data.csv"}],
                  cache_dir=str(root / "cache-b7"), downloader=counting_dl)
r1 = {}
list(s1.open_stream(QUALIFIED_ID, revision="3", pin_report=r1)[0])
list(s2.open_stream(QUALIFIED_ID, revision="3", pin_report={})[0])
v3_file = root / "cache-b7" / "acme__code-pins" / "v3" / "data.csv"
v3_bytes_before = v3_file.read_bytes()
s3 = KaggleSource([{"dataset": HANDLE, "version": 4, "file": "data.csv"}],
                  cache_dir=str(root / "cache-b7"), downloader=counting_dl)
r4 = {}
rows4 = list(s3.open_stream(QUALIFIED_ID, revision="4", pin_report=r4)[0])
ok_b7 = (len(calls) == 2 and calls[0][0].endswith("versions/3") and calls[1][0].endswith("versions/4")
         and r1["pinned"] is True and r4["pinned"] is True and r4["source_version"] == 4
         and v3_file.read_bytes() == v3_bytes_before and v3_file.is_file()
         and rows4 and rows4[0]["solution"] == CODE_B)
record("B7 cache idempotent same version; v4 does not reuse v3 file", "PASS" if ok_b7 else "FAIL",
       f"calls={calls} pinned_v3={r1['pinned']} pinned_v4={r4.get('pinned')} "
       f"v3_file_intact={v3_file.read_bytes() == v3_bytes_before} v4_row={rows4[0]['solution'][:20] if rows4 else None!r}")

# ---------------------------------------------------------------- B5: OWN meta_path blocker, subprocess
BLOCKER = r'''
import sys
class Blocker:
    def find_module(self, name, path=None):
        if name.split(".")[0] in ("kaggle", "kagglehub"):
            return self
        return None
    def load_module(self, name):
        raise ImportError(f"BLOCKED {name}")
class BlockerNew:
    def find_spec(self, name, path=None, target=None):
        if name.split(".")[0] in ("kaggle", "kagglehub"):
            raise ImportError(f"BLOCKED {name}")
        return None
sys.meta_path.insert(0, BlockerNew())
import importlib
try:
    import kagglehub
    print("FATAL: kagglehub importable under blocker")
    sys.exit(3)
except ImportError:
    pass
sys.path.insert(0, r"C:\Git\Dataset Harvester")
import gemma_dataset_harvester as gh
print("MODULE_IMPORTS_WITH_BLOCKER=1")
print("kagglehub_module_returns:", gh._kagglehub_module())
from gemma_dataset_harvester import KaggleSource, KaggleSourceError, HarvesterStateDB
src = KaggleSource([{"dataset": "acme/code-pins", "version": 3, "file": "data.csv"}],
                   cache_dir=r"C:\Users\jmc53\AppData\Local\Temp\opencode\k2qa_block_cache")
rep = {}
try:
    src.open_stream("kaggle:acme/code-pins", pin_report=rep)
    print("FATAL: open_stream did not raise")
    sys.exit(4)
except KaggleSourceError as exc:
    print("OPEN_STREAM_RAISED=KaggleSourceError pinned=%s msg=%r" % (rep.get("pinned"), str(exc)[:90]))
# full pipeline: harvest_category must STATUS it, not crash
import csv, io, json, tempfile
from pathlib import Path
gh.ask_gemma_schema_map = lambda **kw: {"accept": True, "reason": "p", "header_col": "prompt",
    "target_col": "solution", "test_col": None, "is_raw_code_file": False}
root = Path(tempfile.mkdtemp(prefix="k2qa_block_", dir=r"C:\Users\jmc53\AppData\Local\Temp\opencode"))
cfgd = {"top_k": 5, "max_samples_per_dataset": 50, "eval_holdout_ratio": 0.25,
        "output_dir": str(root/"out"), "state_db": str(root/"st.db"),
        "license_allowlist": ["cc0-*"], "license_missing_policy": "allow",
        "local_llm": {"model": "m", "base_url": "http://127.0.0.1:9/v1", "api_key": "k"}}
db = HarvesterStateDB(str(root/"st.db"))
summary = gh.harvest_category("python", {"search_query": "x", "modality": "code"}, cfgd,
    object(), db, dataset_loader=lambda *a, **k: iter(()), source=src)
row = db.dataset_row("kaggle:acme/code-pins", "python")
print("PIPELINE_STATUS=%r attempts=%r detail=%r" % (
    row["status"] if row else None, row.get("attempts") if row else None,
    str(json.loads(row["schema_json"]).get("error_detail"))[:70] if row else None))
print("B5-SENTINEL-OK")
'''
proc = subprocess.run([sys.executable, "-c", BLOCKER], capture_output=True, text=True,
                      cwd=str(REPO), timeout=180)
out = proc.stdout.strip().splitlines()
ok_b5 = (proc.returncode == 0 and any("MODULE_IMPORTS_WITH_BLOCKER=1" in l for l in out)
         and any(l.startswith("kagglehub_module_returns: None") for l in out)
         and any("OPEN_STREAM_RAISED=KaggleSourceError pinned=False" in l and "kagglehub" in l for l in out)
         and any(l.startswith("PIPELINE_STATUS='LOAD_ERROR'") for l in out)
         and any("B5-SENTINEL-OK" in l for l in out))
record("B5 own meta_path blocker: import OK, Kaggle harvest -> LOAD_ERROR status (no crash)",
       "PASS" if ok_b5 else "FAIL",
       f"rc={proc.returncode} out={out} stderr_tail={proc.stderr.strip().splitlines()[-2:] if proc.stderr.strip() else []}")

print()
print("=== KAGGLE-2 QAQC FIRSTHAND SUMMARY ===")
for item, verdict, detail in RESULTS:
    print(f"{verdict:4}  {item}")
fails = [r for r in RESULTS if r[1] != "PASS"]
print(f"TOTAL={len(RESULTS)} FAIL={len(fails)}")
sys.exit(1 if fails else 0)
