"""R-15 iter1 QAQC: reachability probe for module line 2795
(revise pass-2: `if content_sha is None or content_sha in existing: continue`).

Construction (the "staging survived, DB rows lost" state):
  phase 1: a quarantine slot holds a stale record; revise stages the
           REVISED content into the corpus staging file and claims the
           content in the DB.
  phase 2: the DB's content_index / content_category rows are deleted
           (DB restored / rows lost) while the staging file survives;
           the stale quarantine slot is re-seeded and revise runs again
           -> the re-revised candidate's content sha is already in the
           destination staging file -> line 2795 executes.
"""
import shutil
import sys
import tempfile
from pathlib import Path

REPO = Path(r"O:\Data\Programming\Github\Dataset Harvester")
sys.path.insert(0, str(REPO))
import gemma_dataset_harvester as gh  # noqa: E402

TARGET = 2795
hits = []


def tracer(frame, event, arg):
    if event == "line" and frame.f_lineno == TARGET:
        hits.append(frame.f_code.co_name)
    return tracer


def main():
    tmp = Path(tempfile.mkdtemp(prefix="r15_2795c_"))
    out_root = tmp / "out"
    cat = "python"
    out = out_root / cat
    ds_id, sha = "org/x", "sha1"
    stale = "def f():\n    return list(df.iteritems())\n"

    qpath = gh._quarantine_staging_path(out, ds_id, sha)
    qpath.parent.mkdir(parents=True, exist_ok=True)
    gh._atomic_write_jsonl(
        qpath, [{"source_dataset": ds_id, "full_code": stale, "sha": sha, "harvested_at": "t"}]
    )
    db = gh.HarvesterStateDB(str(tmp / "state.db"))
    cfg = {"output_dir": str(out_root), "eval_holdout_ratio": 0.25}

    s1 = gh.revise_category(cat, cfg, db)
    print("phase1 summary:", {k: s1.get(k) for k in ("revised_records", "revision_failed")})
    corpus = gh._corpus_staging_path(out, ds_id, sha)
    print("corpus staging:", corpus.exists(),
          [r.get("full_code") for r in gh._read_jsonl(corpus)] if corpus.exists() else None)

    db.conn.execute("DELETE FROM content_index")
    db.conn.execute("DELETE FROM content_category")
    db.conn.commit()
    revised_code = stale.replace("iteritems", "items")
    print("DB occurrence after delete:",
          db.lookup_category_occurrence(gh._content_sha256(revised_code), cat))

    gh._atomic_write_jsonl(
        qpath, [{"source_dataset": ds_id, "full_code": stale, "sha": sha, "harvested_at": "t"}]
    )

    old = sys.gettrace()
    sys.settrace(tracer)
    try:
        s2 = gh.revise_category(cat, cfg, db)
    finally:
        sys.settrace(old)
    print("phase2 summary:", {k: s2.get(k) for k in ("revised_records", "revision_failed")})
    print(f"line {TARGET} executed:", bool(hits), hits[:3])
    db.close()
    shutil.rmtree(tmp, ignore_errors=True)
    return 0 if hits else 1


if __name__ == "__main__":
    sys.exit(main())
