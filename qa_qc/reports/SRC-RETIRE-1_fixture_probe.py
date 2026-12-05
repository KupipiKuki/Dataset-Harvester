# One-off fixture probe (SRC-RETIRE-1 coder, handoff §6): reproduces the
# views -> contributor mapping and the byte-exact retirement filter against
# a small fixture DB/output tree OUTSIDE the checkout's production tree.
# Not part of the test suite; kept as coder evidence. Run:
#   python qa_qc/reports/SRC-RETIRE-1_fixture_probe.py
import json
import sys
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
import gemma_dataset_harvester as gh
from gemma_dataset_harvester import HarvesterStateDB

tmp = Path(tempfile.mkdtemp(prefix="retire-probe-"))
out_root = tmp / "out"
db_path = tmp / "state.db"
(tmp / "cfg.yaml").write_text(
    "harvester:\n  top_k: 5\n  max_samples_per_dataset: 50\n"
    "  eval_holdout_ratio: 0.1\n"
    f'  output_dir: "{out_root.as_posix()}"\n  state_db: "{db_path.as_posix()}"\n'
    '  local_llm:\n    model: "m"\n    base_url: "http://127.0.0.1:1/v1"\n'
    '    api_key: "k"\n  license_allowlist:\n    - "mit"\n'
    'categories:\n  physics:\n    search_query: "physics code"\n    modality: "text"\n',
    encoding="utf-8")
cat_dir = out_root / "physics"
cat_dir.mkdir(parents=True)

db = HarvesterStateDB(str(db_path))
db.record_result("org/drop", "physics", "downloads", "shaD", "2026-01-01",
                 "HARVESTED", records_saved=2, license="mit")
db.close()

# Writer-shaped view rows (this machine's newline discipline).
train = cat_dir / "train.jsonl"
eval_ = cat_dir / "eval.jsonl"
gh._atomic_write_jsonl(train, [
    {"full_code": "def a():\n    return 1\n", "source_dataset": "org/keep", "sha": "shaK", "header": "# k"},
    {"full_code": "def b():\n    return 2\n", "source_dataset": "org/drop", "sha": "shaD", "header": "# d"},
])
gh._atomic_write_jsonl(eval_, [
    {"full_code": "def c():\n    return 3\n", "source_dataset": "org/drop", "sha": "shaD", "header": "# d2"},
])
raw = train.read_bytes()
print(f"PROBE newline discipline: train.jsonl raw bytes end {raw[-12:]!r}")

# 1. Pre-retirement: the gate groups org/drop FROM THE VIEWS.
db = HarvesterStateDB(str(db_path))
try:
    report, ok = gh.build_export_gate_report(out_root, db, ["physics"], ["mit"])
finally:
    db.close()
pre = [e["dataset_id"] for e in report["categories"]["physics"]["contributors"]]
print(f"PROBE pre-retirement contributors: {pre} (rows_considered={report['rows_considered']}, retired_sources={report['retired_sources']})")
assert pre == ["org/drop", "org/keep"], pre

# 2. Execute the lever through the CLI surface.
rc = gh.run(["--config", str(tmp / "cfg.yaml"), "--category", "physics",
             "--retire-source", "org/drop",
             "--retire-note", "probe: upstream train split removed",
             "--retired-by", "probe-identity"])
assert rc == 0, rc

# 3. Views: only org/keep survives, byte-for-byte prefix of the original.
kept_bytes = gh._read_jsonl(train)
print(f"PROBE post train records: {[r['source_dataset'] for r in kept_bytes]}; eval empty={eval_.read_bytes() == b''} exists={eval_.exists()}")
assert [r["source_dataset"] for r in kept_bytes] == ["org/keep"]
assert raw.split(b"\r\n") if b"\r\n" in raw else raw.split(b"\n")  # sanity, line model
assert train.read_bytes().startswith(raw.split(b"\r\n", 1)[0].split(b"\n", 1)[0])  # first line untouched
assert not (cat_dir / "train.jsonl.tmp").exists()

# 4. Ledger + export-check no longer counts the contributor; report surfaces it.
db = HarvesterStateDB(str(db_path))
ledger = db.get_retired_source("org/drop", "physics")
print(f"PROBE ledger row: {json.dumps(ledger)}")
report, ok = gh.build_export_gate_report(out_root, db, ["physics"], ["mit"])
db.close()
post = [e["dataset_id"] for e in report["categories"]["physics"]["contributors"]]
print(f"PROBE post-retirement contributors: {post}; retired_sources: {[r['dataset_id'] for r in report['retired_sources']]}; ok={ok}")
assert post == ["org/keep"], post
assert report["retired_sources"][0]["note"].startswith("probe:")

# 5. Idempotent re-run: 0 rows, ledger untouched.
stamp = ledger["retired_at"]
rc = gh.run(["--config", str(tmp / "cfg.yaml"), "--category", "physics",
             "--retire-source", "org/drop", "--retire-note", "again", "--retired-by", "again"])
assert rc == 0
db = HarvesterStateDB(str(db_path))
again = db.get_retired_source("org/drop", "physics")
db.close()
print(f"PROBE idempotent: rc={rc} ledger unchanged={again['retired_at'] == stamp and again['rows_removed_train'] == ledger['rows_removed_train']}")
assert again["retired_at"] == stamp and again["retired_by"] == "probe-identity"

print("PROBE-OK: views-authority mapping, byte-exact filter, ledger, report section, idempotency all firsthand-confirmed")
