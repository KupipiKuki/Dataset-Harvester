#!/usr/bin/env python3
"""Build the approved PRODUCTION_REQUALIFICATION release generation.

Reads the approved candidate read-only, verifies the gate/inventory/fingerprint,
and writes a self-contained release package plus a zip under the ops workspace.
Does not modify the candidate, the repo, or any production data.
"""
from __future__ import annotations

import datetime
import hashlib
import json
import pathlib
import platform
import re
import shutil
import sqlite3
import subprocess
import sys
import zipfile

import yaml

REPO = pathlib.Path(r"O:\Data\Programming\Github\Dataset Harvester")
CAND = pathlib.Path(r"O:\Data\Programming\Github\DatasetHarvester_Ops\PRODUCTION_REQUALIFICATION_2026-12-03\candidate")
OUT = CAND.parent / "release" / "R-2026-12-05"
CATS = ("python", "physics", "chemistry", "biology", "electrical")
EXPECT_ROWS = 29337
EXPECT_CONTRIB = 90
GENERATION = "R-2026-12-05"


def sha256(path: pathlib.Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as fh:
        for chunk in iter(lambda: fh.read(65536), b""):
            h.update(chunk)
    return h.hexdigest()


def write_json(path: pathlib.Path, payload: object) -> None:
    path.write_text(json.dumps(payload, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")


def main() -> int:
    now = datetime.datetime.now(datetime.timezone.utc).isoformat()
    if OUT.exists():
        shutil.rmtree(OUT)
    (OUT / "corpus").mkdir(parents=True)
    (OUT / "metadata").mkdir()
    (OUT / "evidence").mkdir()

    # --- load authoritative evidence -------------------------------------------------
    gate = json.loads((CAND / "export_gate_report_post_deferral.json").read_text(encoding="utf-8"))
    duplicate = json.loads((CAND / "duplicate_report_post_deferral.json").read_text(encoding="utf-8"))
    fingerprint = json.loads((CAND / "promotion_readiness_fingerprint_refrozen.json").read_text(encoding="utf-8"))
    old_fingerprint = json.loads((CAND / "promotion_readiness_fingerprint.json").read_text(encoding="utf-8"))
    if gate["rows_considered"] != EXPECT_ROWS or gate.get("contributors_total") != EXPECT_CONTRIB:
        raise SystemExit(f"gate mismatch: {gate['rows_considered']} / {gate.get('contributors_total')}")
    if gate["contributors_blocked"] or gate["view_failures_total"]:
        raise SystemExit("gate is not clean")
    frozen = CAND / "frozen_harvester_state_v10.db"
    if not frozen.exists() or sha256(frozen) != "a46f59971ee85f6a2f95b51684f730183b9c743d15653be51102c08e5f400f93":
        raise SystemExit("frozen DB missing or hash mismatch")

    # --- corpus views + per-view hashes ----------------------------------------------
    views = {}
    for cat in CATS:
        views[cat] = {}
        for split in ("train", "eval"):
            src = CAND / "harvested_datasets" / cat / f"{split}.jsonl"
            dst = OUT / "corpus" / cat / f"{split}.jsonl"
            dst.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(src, dst)
            n = sum(1 for line in dst.read_text(encoding="utf-8").splitlines() if line.strip())
            digest = sha256(dst)
            expected = fingerprint["views"][cat][split]
            if n != expected["rows"] or digest != expected["sha256"]:
                raise SystemExit(f"view mismatch {cat}/{split}: {n} rows, {digest}")
            views[cat][split] = {"rows": n, "sha256": digest, "bytes": dst.stat().st_size}
    total_rows = sum(v["rows"] for c in views.values() for v in c.values())
    train_rows = sum(v["rows"] for c in views.values() for k, v in c.items() if k == "train")
    eval_rows = total_rows - train_rows
    if total_rows != EXPECT_ROWS:
        raise SystemExit(f"total rows {total_rows} != {EXPECT_ROWS}")

    # --- source inventory + license/split evidence -----------------------------------
    con = sqlite3.connect(f"file:{CAND / 'harvester_state.db'}?mode=ro", uri=True)
    decisions = {}
    for row in con.execute("select dataset_id,category,sha,decision,decided_by,decided_at,note from license_decisions"):
        decisions[(row[0], row[1], row[2])] = {
            "decision": row[3], "decided_by": row[4], "decided_at": row[5], "note": row[6]
        }
    split_decisions = {}
    for row in con.execute("select dataset_id,split,decision,decided_by,decided_at,note from split_role_decisions"):
        split_decisions[(row[0], row[1])] = {
            "decision": row[2], "decided_by": row[3], "decided_at": row[4], "note": row[5]
        }
    retired = [dict(zip([d[0] for d in con.execute("select * from retired_sources limit 1").description], r))
               for r in con.execute("select * from retired_sources order by category,dataset_id")]
    deferred = [dict(zip([d[0] for d in con.execute("select * from deferred_sources limit 1").description], r))
                for r in con.execute("select * from deferred_sources order by category,dataset_id")]
    con.close()

    def find_sidecar(cat: str, dataset: str, revision: str) -> dict:
        for p in sorted((CAND / "harvested_datasets" / cat / "staging").glob(f"*@{revision}.provenance.json")):
            try:
                side = json.loads(p.read_text(encoding="utf-8"))
            except ValueError:
                continue
            if side.get("dataset_id") == dataset:
                return {
                    "path": str(p),
                    "split": side.get("split"),
                    "split_role": side.get("split_role"),
                    "revision_pinned_preview": side.get("revision_pinned_preview"),
                    "revision_pinned_bulk": side.get("revision_pinned_bulk"),
                    "staging_sha256": side.get("staging_sha256"),
                    "records_staged": side.get("records_staged"),
                    "quarantined_staged": side.get("quarantined_staged"),
                }
        return {}

    sources = []
    for cat in CATS:
        for e in gate["categories"][cat]["contributors"]:
            key = (e["dataset_id"], cat, e["revision"])
            entry = {
                "dataset_id": e["dataset_id"],
                "category": cat,
                "revision": e["revision"],
                "rows": e["rows"],
                "views": e.get("views"),
                "verdict": e.get("verdict"),
                "reason": e.get("reason"),
                "state_license": e.get("state_license"),
                "state_status": e.get("state_status"),
                "license_decision": decisions.get(key),
                "provenance": find_sidecar(cat, e["dataset_id"], e["revision"]),
            }
            split_role = (entry["provenance"] or {}).get("split")
            if split_role and split_role not in ("train", "training"):
                entry["split_role_decision"] = split_decisions.get((e["dataset_id"], split_role))
            sources.append(entry)
    sources.sort(key=lambda x: (x["category"], x["dataset_id"]))
    if len(sources) != EXPECT_CONTRIB:
        raise SystemExit(f"source inventory {len(sources)} != {EXPECT_CONTRIB}")

    license_counts: dict[str, int] = {}
    reason_counts: dict[str, int] = {}
    for s in sources:
        lic = s.get("state_license") or "missing"
        license_counts[lic] = license_counts.get(lic, 0) + 1
        reason_counts[s["reason"]] = reason_counts.get(s["reason"], 0) + 1
    write_json(OUT / "metadata" / "sources.json", {
        "generation": GENERATION,
        "count": len(sources),
        "license_counts": dict(sorted(license_counts.items())),
        "reason_counts": dict(sorted(reason_counts.items())),
        "sources": sources,
    })

    # --- exclusions (no rows shipped) -------------------------------------------------
    def archive_check(row: dict) -> dict:
        p = pathlib.Path(row["archive_path"])
        return {
            "archive_exists": p.exists(),
            "archive_sha256_verified": p.exists() and sha256(p) == row["archive_sha256"],
            "archive_bytes_on_disk": p.stat().st_size if p.exists() else None,
            "provenance_exists": pathlib.Path(str(p) + ".provenance.json").exists(),
        }
    for row in deferred:
        row["archive_check"] = archive_check(row)
    write_json(OUT / "metadata" / "exclusions.json", {
        "generation": GENERATION,
        "note": "Excluded from the release corpus. Retired sources are permanently excluded by the 2026-12-04 ruling; deferred sources are preserved in pending-verification archives outside this package.",
        "retired_count": len(retired),
        "retired_rows": sum(r["rows_removed_train"] + r["rows_removed_eval"] for r in retired),
        "deferred_count": len(deferred),
        "deferred_rows": sum(r["rows_deferred_train"] + r["rows_deferred_eval"] for r in deferred),
        "retired": retired,
        "deferred": deferred,
    })

    # --- effective config (secrets omitted) -------------------------------------------
    cfg_raw = (CAND / "production_categories_candidate.yaml").read_text(encoding="utf-8")
    cfg_obj = yaml.safe_load(cfg_raw)
    cfg_lines = []
    for line in cfg_raw.splitlines():
        s = line.strip()
        if s.startswith("output_dir:"):
            line = '  output_dir: "<workspace>/harvested_datasets"'
        elif s.startswith("state_db:"):
            line = '  state_db: "<workspace>/harvester_state.db"'
        elif s.startswith("api_key:"):
            line = '    api_key: "<redacted>"'
        cfg_lines.append(line)
    (OUT / "metadata" / "config_effective.yaml").write_text(
        "# Effective generation config. Secrets omitted; output/state paths are placeholders.\n"
        + "\n".join(cfg_lines) + "\n", encoding="utf-8")

    # --- environment / model ----------------------------------------------------------
    def mod_version(name: str) -> str:
        try:
            m = __import__(name)
            return getattr(m, "__version__", "unknown")
        except Exception:
            return "not installed"
    env = {
        "python": sys.version.split()[0],
        "platform": platform.platform(),
        "executable": sys.executable,
        "sqlite": sqlite3.sqlite_version,
        "dependencies": {
            "PyYAML": mod_version("yaml"),
            "huggingface_hub": mod_version("huggingface_hub"),
            "datasets": mod_version("datasets"),
        },
        "model": {
            "id": "/home/kupipi/.cache/huggingface/hub/models--unsloth--gemma-4-31B-it-GGUF/snapshots/c1ac76e99d5513b141e8adde7288b85c3f9c32ec/gemma-4-31B-it-UD-Q4_K_XL.gguf",
            "base_url": "http://192.168.1.138:9931/v1",
            "runtime": "llama-server (n_ctx 32768 after the operator restart)",
            "note": "Local inference model; not shipped. The operator report records the alias-to-GGUF-path change at the same weights/quant.",
        },
        "code": {
            "release_revision": "7820d11",
            "repo_head_at_approval": "ebe8805",
            "harvester_version": "0.9.0-live12",
            "corpus_harvest_version": "0.9.0-live9",
            "state_schema_version": 10,
            "corpus_harvest_state_schema": 8,
        },
    }
    write_json(OUT / "metadata" / "environment.json", env)

    # --- copy evidence ---------------------------------------------------------------
    evidence_files = {
        "export_gate_report.json": CAND / "export_gate_report_post_deferral.json",
        "duplicate_report.json": CAND / "duplicate_report_post_deferral.json",
        "fingerprint_original.json": CAND / "promotion_readiness_fingerprint.json",
        "fingerprint_refrozen.json": CAND / "promotion_readiness_fingerprint_refrozen.json",
    }
    repo_reports = {
        "promotion_approval.md": "PROMOTION_APPROVAL_2026-12-05.md",
        "promotion_rereview.md": "PRODUCTION_REQUALIFICATION_promotion_rereview.md",
        "promotion_review_hold.md": "PRODUCTION_REQUALIFICATION_promotion_review.md",
        "promotion_remediation.md": "PRODUCTION_REQUALIFICATION_promotion_remediation.md",
        "promotion_correction.md": "PROMOTION_RULING_2026-12-05_correction.md",
        "final_return.md": "PRODUCTION_REQUALIFICATION_final_return.md",
        "handoff_verification.md": "PRODUCTION_REQUALIFICATION_handoff_verification.md",
    }
    evidence_hashes = {}
    for name, src in evidence_files.items():
        dst = OUT / "evidence" / name
        shutil.copy2(src, dst)
        evidence_hashes[name] = {"sha256": sha256(dst), "bytes": dst.stat().st_size}
    for name, src_name in repo_reports.items():
        src = REPO / "qa_qc" / "reports" / src_name
        if src.exists():
            dst = OUT / "evidence" / name
            shutil.copy2(src, dst)
            evidence_hashes[name] = {"sha256": sha256(dst), "bytes": dst.stat().st_size}

    # --- manifest --------------------------------------------------------------------
    manifest = {
        "generation_id": GENERATION,
        "created_at": now,
        "status": "PROMOTION_APPROVED",
        "candidate": str(CAND),
        "corpus": {
            "rows": total_rows, "train": train_rows, "eval": eval_rows,
            "categories": {cat: {"rows": sum(v["rows"] for v in views[cat].values()), "views": views[cat]} for cat in CATS},
        },
        "code": env["code"],
        "model": env["model"],
        "config": {"path": "metadata/config_effective.yaml", "sha256": sha256(OUT / "metadata" / "config_effective.yaml"),
                   "note": "API key redacted; output/state paths are placeholders."},
        "policy": {
            "license_allowlist": list(cfg_obj["harvester"].get("license_allowlist", [])),
            "license_missing_policy": cfg_obj["harvester"].get("license_missing_policy"),
            "license_decisions": "58 revision-scoped allows (53 missing + 5 custom 'other'), reviewer Jason Cheers (operator, owner), 2026-12-04",
            "split_role_decisions": "1 allow: voynow/python-repos-metadata-and-code split 'filedata'",
            "schemas": {"export_gate": 1, "duplicate_report": 1, "deferred_provenance": "deferred-source.v1", "state": 10},
        },
        "runtime": env,
        "corpus_delta": {
            "baseline_rows": 30237,
            "requalified_rows": 32179,
            "after_retirement_rows": 31647,
            "released_rows": total_rows,
            "retired_sources": 9, "retired_rows": 532,
            "deferred_sources": 5, "deferred_rows": 2310,
            "released_minus_baseline": total_rows - 30237,
            "released_minus_requalified": total_rows - 32179,
            "per_category": {
                "python": {"baseline": 14157, "requalified": 15422, "after_retirement": 15422, "released": 13422},
                "physics": {"baseline": 4519, "requalified": 4700, "after_retirement": 4200, "released": 4200},
                "chemistry": {"baseline": 4304, "requalified": 4800, "after_retirement": 4788, "released": 4788},
                "biology": {"baseline": 3757, "requalified": 3757, "after_retirement": 3745, "released": 3435},
                "electrical": {"baseline": 3500, "requalified": 3500, "after_retirement": 3492, "released": 3492},
            },
            "contributors": {"allowed": 90, "baseline_requalified": 84, "new": 6, "unresolved": 14,
                             "retired": 9, "deferred": 5},
        },
        "quality": {
            "exact_record_pairs": duplicate["totals"]["classes"]["exact_record"]["pairs"],
            "target_pairs": duplicate["totals"]["classes"]["target"]["pairs"],
            "target_note": "37 generic one-character answers across unrelated categories; all within a split; not leakage.",
            "header_distinct_cross_split": 68,
            "header_all_pairs": duplicate["totals"]["classes"]["header"]["pairs"],
            "header_cross_split_pairs": duplicate["totals"]["classes"]["header"]["pair_split"]["same_source_cross_split"] + duplicate["totals"]["classes"]["header"]["pair_split"]["cross_source_cross_split"],
            "header_owner_acceptance": "accepted as-is 2026-12-05; electrical boilerplate 10,527 = 92.7% of cross-split, +450 variant = 96.7%.",
            "near_pairs": duplicate["totals"]["classes"]["near"]["pairs"],
            "near_note": "MinHash/LSH lower bound; 20 buckets over cap; not truncated.",
        },
        "rollback": {
            "snapshot": "SNAP-20261203-PROD-BASE",
            "snapshot_db_sha256": "70bfab185a1d9f46d5999299dab19bf5d57b278dbbad4da5cbad70b4a6245016",
            "pre_retirement_backup": r"O:\Data\Programming\Github\DatasetHarvester_Ops\PRODUCTION_REQUALIFICATION_2026-12-03\evidence\pre_retirement_views_20261205T0206Z",
            "pre_deferral_backup": r"O:\Data\Programming\Github\DatasetHarvester_Ops\PRODUCTION_REQUALIFICATION_2026-12-03\evidence\pre_deferral_views_20261205T0636Z",
            "frozen_db": str(frozen),
            "frozen_db_sha256": sha256(frozen),
        },
        "evidence": {
            "files": evidence_hashes,
            "source_inventory": "metadata/sources.json",
            "exclusions": "metadata/exclusions.json",
            "environment": "metadata/environment.json",
            "promotion_approval": "evidence/promotion_approval.md",
        },
        "verification": {
            "checksums": "SHA256SUMS / checksums.json",
            "row_counts": "corpus/<category>/{train,eval}.jsonl line counts equal corpus.categories.*.rows",
            "gate_report": "evidence/export_gate_report.json: exit 0, 29337 rows, 90 contributors, 0 blocked, 0 view failures",
            "note": "The export gate replay requires the candidate staging sidecars; the package ships the approved corpus + gate/replay evidence, not the staging workspace.",
        },
    }
    write_json(OUT / "MANIFEST.json", manifest)

    # --- README + license ------------------------------------------------------------
    rows_table = "\n".join(
        f"| {cat} | {views[cat]['train']['rows']:,} | {views[cat]['eval']['rows']:,} | {views[cat]['train']['rows'] + views[cat]['eval']['rows']:,} | `{views[cat]['train']['sha256'][:16]}…` |"
        for cat in CATS)
    readme = f"""# {GENERATION} — Gemma Dataset Harvester release generation

**Status: PROMOTION APPROVED.** Corpus: **{total_rows:,} rows** ({train_rows:,} train / {eval_rows:,} eval) across five categories.

## Contents

| Path | Contents |
| --- | --- |
| `corpus/<category>/train.jsonl`, `eval.jsonl` | Released QA/code pairs |
| `MANIFEST.json` | Generation manifest (code, config, model, policy, runtime, delta, quality, rollback, evidence) |
| `metadata/sources.json` | Per-source inventory: revision, rows, license, decision, split role, revision pins |
| `metadata/exclusions.json` | 9 retired + 5 deferred sources (not shipped; evidence + archive hashes) |
| `metadata/config_effective.yaml` | Effective config; API key redacted, paths placeholders |
| `metadata/environment.json` | Runtime, dependency and model identity |
| `evidence/` | Gate report, duplicate report, fingerprints, promotion approval/review/remediation |
| `SHA256SUMS`, `checksums.json` | Integrity manifest |
| `LICENSE` | Code license (Apache-2.0) |

## Corpus

| Category | Train | Eval | Total | Train sha256 |
| --- | ---: | ---: | ---: | --- |
{rows_table}
| **Total** | **{train_rows:,}** | **{eval_rows:,}** | **{total_rows:,}** | |

Record schema: `domain`, `header`, `full_code`, `unit_tests`, `source_dataset`, `sha`, `harvested_at`.
The `header` is the question/instruction side and `full_code` the target; `source_dataset` + `sha` identify the upstream revision.

## Exclusions

- **9 retired** sources (532 rows) — permanently excluded by the 2026-12-04 ruling (8 upstream train-split removals + 1 model rejection).
- **5 deferred** sources (2,310 rows; 2,263 unique) — preserved in pending-verification archives outside this package; see `metadata/exclusions.json` for paths/hashes.
- 14 sources / 2,842 rows are therefore not shipped; the requalified candidate had {32179:,} rows.

## License

- Code: Apache-2.0 (see `LICENSE`).
- Data: per-source licenses are recorded in `metadata/sources.json`; **58** decisions (53 missing-license, 5 custom `other`) were explicitly allowed by the owner, and **32** sources resolved by the allowlist. NC/ND licenses are excluded by policy. Consumers must comply with each source's license.
- See `metadata/sources.json` → `license_counts` and each source's `license_decision`.

## Quality / split invariants

- Exact-record overlap: **0**.
- Target (`full_code`) duplicates: **37** generic one-character pairs across unrelated categories, all within a split; not leakage.
- Header overlap: **68 distinct** cross-split values; **68,114** all matching pairs; **11,356** train/eval pairs. The electrical boilerplate is 10,527 pairs (92.7% of cross-split; +450 variant = 96.7%) and is recorded as a template-repeat/data-quality note. The owner accepted the 68 as-is on 2026-12-05.
- Near-duplicates: 1,727 estimated pairs (MinHash/LSH lower bound; 20 buckets over cap; not truncated).
- Freshness: python `python_ast`; QA categories `passthrough` with the profile verifiers (`sympy_symbolic` / `factual_qa`) — the external freshness auditor is a stub.

## Verification

```powershell
# Hash integrity
Get-FileHash corpus\\*\\*.jsonl -Algorithm SHA256
# Compare against MANIFEST.json / SHA256SUMS; line counts
(Get-Content corpus\\python\\train.jsonl | Measure-Object -Line).Lines   # 12073
```

The authoritative gate replay and fingerprints are in `evidence/`; the gate requires the candidate staging sidecars, which are intentionally not shipped.

## Rollback

- Snapshot `SNAP-20261203-PROD-BASE` (pre-requalification; DB sha `70bfab18…`).
- Pre-retirement backup (32,179 rows) and pre-deferral backup (31,647 rows) are in the ops evidence workspace.
- Frozen DB for the approved state: `{frozen}` (sha `{sha256(frozen)}`).

## Generation identity

- Code: `7820d11` (harvester `0.9.0-live12`); corpus harvested at `0.9.0-live9`.
- Model: `{env['model']['id']}` (local; not shipped).
- State schema: 10; gate schema 1; duplicate schema 1.
- Corpus delta: baseline 30,237 → requalified 32,179 → released {total_rows:,}; 9 retired (532) + 5 deferred (2,310).

Known outstanding items are listed in the repo release record (`qa_qc/reports/RELEASE_PACKAGE_2026-12-05.md`).
"""
    (OUT / "README.md").write_text(readme, encoding="utf-8")
    shutil.copy2(REPO / "LICENSE", OUT / "LICENSE")
    lic_lines = ["# Source licenses", "",
                 "The data corpus is a compilation of per-source datasets. The authoritative per-source license and decision are in `metadata/sources.json`.", "",
                 "## Counts", ""]
    for lic, n in sorted(license_counts.items(), key=lambda kv: (-kv[1], kv[0])):
        lic_lines.append(f"- `{lic}`: {n} source(s)")
    lic_lines += ["", "## Policy", "",
                  "- Missing license: allowed with warning by owner policy (2026-11-29).",
                  "- Custom `other`: allowed by the owner allowlist entry `other`.",
                  "- NC/ND licenses are excluded by policy.",
                  "- All 58 decisions were recorded through the CLI, revision-scoped, reviewer Jason Cheers (operator, owner), 2026-12-04.",
                  "", "## Code", "", "Apache-2.0 — see `LICENSE`.", ""]
    (OUT / "LICENSES.md").write_text("\n".join(lic_lines), encoding="utf-8")

    # --- checksums -------------------------------------------------------------------
    files = sorted(p for p in OUT.rglob("*") if p.is_file() and p.name not in ("SHA256SUMS", "checksums.json"))
    checksums = {str(p.relative_to(OUT)).replace("\\", "/"): {"sha256": sha256(p), "bytes": p.stat().st_size} for p in files}
    write_json(OUT / "checksums.json", {"generation": GENERATION, "files": checksums})
    sums = dict(checksums)
    sums["checksums.json"] = {"sha256": sha256(OUT / "checksums.json"), "bytes": (OUT / "checksums.json").stat().st_size}
    lines = [f"{v['sha256']}  {k}" for k, v in sums.items()]
    (OUT / "SHA256SUMS").write_text("\n".join(lines) + "\n", encoding="utf-8")

    # --- zip -------------------------------------------------------------------------
    zip_path = CAND.parent / "release" / f"{GENERATION}.zip"
    if zip_path.exists():
        zip_path.unlink()
    with zipfile.ZipFile(zip_path, "w", zipfile.ZIP_DEFLATED) as zf:
        for p in sorted(OUT.rglob("*")):
            if p.is_file():
                zf.write(p, arcname=str(p.relative_to(OUT.parent)))
    zip_sha = sha256(zip_path)
    (CAND.parent / "release" / f"{GENERATION}.zip.sha256").write_text(f"{zip_sha}  {zip_path.name}\n", encoding="utf-8")

    summary = {
        "generation": GENERATION,
        "created_at": now,
        "package_dir": str(OUT),
        "zip": str(zip_path),
        "zip_sha256": zip_sha,
        "rows": total_rows,
        "train": train_rows,
        "eval": eval_rows,
        "contributors": len(sources),
        "license_counts": dict(sorted(license_counts.items())),
        "reason_counts": dict(sorted(reason_counts.items())),
        "retired": len(retired),
        "retired_rows": sum(r["rows_removed_train"] + r["rows_removed_eval"] for r in retired),
        "deferred": len(deferred),
        "deferred_rows": sum(r["rows_deferred_train"] + r["rows_deferred_eval"] for r in deferred),
        "files": len(files) + 2,
        "frozen_db_sha256": sha256(frozen),
        "manifest_sha256": sha256(OUT / "MANIFEST.json"),
        "sha256sums_sha256": sha256(OUT / "SHA256SUMS"),
    }
    write_json(CAND.parent / "release" / f"{GENERATION}_build.json", summary)
    print(json.dumps(summary, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())