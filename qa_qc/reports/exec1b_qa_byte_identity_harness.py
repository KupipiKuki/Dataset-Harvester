"""EXEC-1B QAQC evidence: B1 unconfigured byte-identity harness.

Runs an UNCONFIGURED harvest (category without a `verifier` key) over four
CRAFTED datasets and dumps a normalized JSON snapshot of every observable
the B1 criterion names: candidate ids/order, counters, staging bytes, state
rows, manifest.

Usage:  python exec1b_qa_byte_identity_harness.py <repo_root> <out_json>

The SAME file is executed against the base worktree (f2d697d) and the
working tree; the two snapshots are compared field-by-field by the driver.
CRAFTED fixtures only -- no real corpus code is ever executed (the default
python_ast strategy never executes anything).
"""

import hashlib
import json
import os
import re
import sys
import sqlite3
from pathlib import Path

REPO = Path(sys.argv[1]).resolve()
OUT = Path(sys.argv[2]).resolve()
sys.path.insert(0, str(REPO))

import gemma_dataset_harvester as gh  # noqa: E402


# --------------------------------------------------------------- crafted data
CODE_UPPER = "s = input()\nprint(s.upper())\n"
CODE_LOWER = "s = input()\nprint(s.lower())\n"
CODE_HOSTILE = "import os\ns = input()\nprint(os.getcwd(), s)\n"
CODE_DEPRECATED = "import numpy as np\nx = np.bool\nprint(x)\n"


def pair(i, o):
    return repr({"input": i, "output": o})


DATASETS = [
    ("org/io-pass", "sha-a", "2026-01-01", [{"content": CODE_UPPER, "tests": pair("abc", "ABC")}]),
    ("org/io-mismatch", "sha-b", "2026-01-02", [{"content": CODE_LOWER, "tests": pair("abc", "ABC")}]),
    ("org/gate-hostile", "sha-c", "2026-01-03", [{"content": CODE_HOSTILE, "tests": pair("abc", "abc")}]),
    ("org/deprecated", "sha-d", "2026-01-04", [{"content": CODE_DEPRECATED, "tests": json.dumps({"tolerance": 1e-6})}]),
]

TEST_MAP = {
    "accept": True,
    "reason": "code column with tests column",
    "header_col": None,
    "target_col": "content",
    "test_col": "tests",
    "is_raw_code_file": False,
}


class _Card:
    def __init__(self, license):
        self.license = license


class _DS:
    def __init__(self, id, sha, last_modified, card_data=None):
        self.id = id
        self.sha = sha
        self.last_modified = last_modified
        self.gated = False
        self.license = None
        self.card_data = card_data


class _API:
    def __init__(self, items):
        self.items = items

    def list_datasets(self, search=None, sort=None, limit=None, expand=None):
        return list(self.items)


STREAMS = {ds_id: list(rows) for ds_id, _s, _l, rows in DATASETS}


# --------------------------------------------------------------- normalizers
VOLATILE_KEYS = {
    "harvested_at", "updated_at", "started_at", "finished_at", "generated_at",
    "timestamp", "run_started", "run_finished",
}


def _strip_volatile(obj):
    """Recursively drop volatile stamp keys and normalize path/ids."""
    if isinstance(obj, dict):
        out = {}
        for k, v in obj.items():
            if k in VOLATILE_KEYS:
                continue
            out[k] = _strip_volatile(v)
        return out
    if isinstance(obj, list):
        return [_strip_volatile(v) for v in obj]
    if isinstance(obj, str):
        s = obj.replace(str(OUT.parent), "<PATH>")
        s = s.replace(str(REPO), "<REPO>")
        s = re.sub(r"\d{4}-\d{2}-\d{2}[T ]\d{2}:\d{2}:\d{2}(\.\d+)?Z?", "<TS>", s)
        s = re.sub(r"\b[0-9a-f]{64}\b", "<SHA256>", s)
        return s
    return obj


def main():
    workdir = Path(sys.argv[3]).resolve()
    workdir.mkdir(parents=True, exist_ok=True)
    out_dir = workdir / "out"
    db_path = workdir / "state.db"

    items = [_DS(i, s, l, _Card("mit")) for i, s, l, _r in DATASETS]

    gh.HfApi = lambda: _API(items)
    gh.hf_load_dataset = lambda ds_id, split="train", streaming=True: iter(list(STREAMS[ds_id]))
    gh.ask_gemma_schema_map = lambda **kw: dict(TEST_MAP)

    cfg = {
        "harvester": {
            "top_k": 20,
            "max_samples_per_dataset": 50,
            "eval_holdout_ratio": 0.25,
            "output_dir": str(out_dir),
            "state_db": str(db_path),
            "license_missing_policy": "allow",
            "license_allowlist": ["mit"],
            "local_llm": {"model": "gemma3:12b", "base_url": "http://127.0.0.1:1/v1", "api_key": "local"},
        },
        # UNCONFIGURED: no `verifier` key anywhere.
        "categories": {
            "python": {"search_query": "python code", "modality": "code"},
        },
    }
    cfg_path = workdir / "categories.yaml"
    cfg_path.write_text(json.dumps(cfg), encoding="utf-8")

    rc = gh.run(["--config", str(cfg_path)])

    snapshot = {"rc": rc}

    # ---- manifest
    man_path = out_dir / "harvest_manifest.json"
    manifest = json.loads(man_path.read_text(encoding="utf-8")) if man_path.exists() else {}
    man = _strip_volatile(manifest)
    # harvester_version is the ONE intended observable difference (B8 bump).
    for scope in ("run",):
        if isinstance(man.get(scope), dict) and "harvester_version" in man[scope]:
            man[scope]["harvester_version"] = "<BUMPED>"
    snapshot["manifest"] = man
    # explicit: the new key must be ABSENT everywhere
    stats_in_manifest = "executed_test_stats" in json.dumps(manifest)
    snapshot["stats_key_in_manifest"] = stats_in_manifest

    # ---- candidate ids / order
    snapshot["dataset_entry_order"] = [d.get("dataset_id") for d in manifest.get("datasets", [])]

    # ---- staging bytes (hash per file, volatile stripped)
    staging_dir = out_dir / "python" / "staging"
    stage = {}
    if staging_dir.exists():
        for p in sorted(staging_dir.rglob("*")):
            if not p.is_file():
                continue
            raw = p.read_text(encoding="utf-8", errors="replace")
            lines = []
            for line in raw.splitlines():
                if not line.strip():
                    continue
                try:
                    rec = json.loads(line)
                except Exception:
                    lines.append("<unparsed>")
                    continue
                lines.append(json.dumps(_strip_volatile(rec), sort_keys=True, ensure_ascii=True))
            body = "\n".join(lines)
            stage[str(p.relative_to(staging_dir)).replace("\\", "/")] = hashlib.sha256(
                body.encode("utf-8")
            ).hexdigest()
    snapshot["staging_hashes"] = stage
    snapshot["stats_key_in_staging"] = "executed_test_stats" in json.dumps(stage)

    # ---- state rows
    rows = []
    if db_path.exists():
        conn = sqlite3.connect(str(db_path))
        conn.row_factory = sqlite3.Row
        try:
            for r in conn.execute(
                "SELECT * FROM harvested_datasets ORDER BY category, dataset_id"
            ):
                d = dict(r)
                sj = d.get("schema_json")
                if sj:
                    try:
                        d["schema_json"] = json.dumps(
                            _strip_volatile(json.loads(sj)), sort_keys=True, ensure_ascii=True
                        )
                    except Exception:
                        d["schema_json"] = "<unparsed>"
                rows.append(d)
        finally:
            conn.close()
    snapshot["state_rows"] = rows
    snapshot["stats_key_in_payload"] = "executed_test_stats" in json.dumps(rows)
    snapshot["census_key_in_payload"] = "test_payload_census" in json.dumps(rows)

    # ---- counters (summary)
    summary = manifest.get("summary", {})
    snapshot["counters"] = _strip_volatile(summary)

    OUT.write_text(json.dumps(snapshot, indent=2, sort_keys=True), encoding="utf-8")
    print("HARNESS OK rc=%s manifest_datasets=%s staging_files=%d state_rows=%d"
          % (rc, len(manifest.get("datasets", [])), len(stage), len(rows)))
    print("stats_key_in_manifest=%s stats_key_in_staging=%s stats_key_in_payload=%s"
          % (stats_in_manifest, snapshot["stats_key_in_staging"], snapshot["stats_key_in_payload"]))


if __name__ == "__main__":
    main()
