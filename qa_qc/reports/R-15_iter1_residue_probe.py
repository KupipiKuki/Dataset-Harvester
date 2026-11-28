"""R-15 iter1 QAQC: independent reachability probe for the 3 uncovered
"defensive-by-construction" continue statements the coder declared
(module lines 2316, 2354, 2795).

Method: run the candidate reaching input under `coverage` (or a line
tracer) and report whether the target line executes.
"""
import shutil
import sys
import tempfile
from pathlib import Path

REPO = Path(r"O:\Data\Programming\Github\Dataset Harvester")
sys.path.insert(0, str(REPO))
import gemma_dataset_harvester as gh  # noqa: E402

TARGETS = {2316: "codemod dotted attr not in dotted_attrs",
           2354: "_apply_token_edits row out of range",
           2795: "revise pass-2 duplicate/None content sha"}


def tracer_for(target_line):
    """Return a callable that runs fn and reports whether target_line ran."""
    hits = []

    def tracer(frame, event, arg):
        if event == "line" and frame.f_lineno == target_line:
            hits.append(frame.f_code.co_name)
        return tracer

    return hits, tracer


def probe_2316():
    """2316: `if attr not in dotted_attrs: continue` â€” is it reachable?
    dotted_attrs comes from _deprecated_symbol_patterns(), which derives
    from the SAME DEPRECATED_SYMBOLS; check whether the two can diverge."""
    import ast
    src = (REPO / "gemma_dataset_harvester.py").read_text(encoding="utf-8")
    tree = ast.parse(src)
    fn = next(n for n in ast.walk(tree)
              if isinstance(n, ast.FunctionDef) and n.name == "_deprecated_symbol_patterns")
    print("  _deprecated_symbol_patterns source:")
    for line in ast.get_source_segment(src, fn).splitlines():
        print("    ", line)
    # empirical: for every dotted symbol in the shipped set, is the attr a key?
    dotted, bare = gh._deprecated_symbol_patterns()
    print("  dotted attrs:", sorted(dotted))
    print("  DEPRECATED_SYMBOLS:", sorted(gh.DEPRECATED_SYMBOLS))
    unreachable = all(
        s.split(".", 1)[1] in dotted
        for s in gh.DEPRECATED_SYMBOLS if "." in s
    )
    print("  every dotted symbol's attr is a dotted_attrs key:", unreachable)
    return unreachable


def probe_2354():
    """2354: `_apply_token_edits` skips edits whose row is outside
    `source.split("\\n")`. A bare-\\r source has MORE tokenizer rows than
    split("\\n") lines -> reachable?"""
    hits, tracer = tracer_for(2354)
    src = "def f():\r    return list(df.iteritems())\r"
    old = sys.gettrace()
    sys.settrace(tracer)
    try:
        out, rules = gh._rewrite_deprecated_code(src)
    finally:
        sys.settrace(old)
    print("  input repr:", repr(src))
    print("  rules:", rules)
    print("  output repr:", repr(out))
    print("  line 2354 executed:", bool(hits))
    return bool(hits)


def probe_2795():
    """2795: revise pass 2 skips a record whose content sha is already
    in the destination corpus staging file. Construct: corpus staging
    already holds the REVISED content while the DB has no occurrence
    row (the staging-without-DB-row state)."""
    hits, tracer = tracer_for(2795)
    tmp = Path(tempfile.mkdtemp(prefix="r15_2795_"))
    out = tmp / "out"
    cat = "python"
    staging = out / cat / "staging"
    staging.mkdir(parents=True)
    qstage = staging / "quarantine"
    qstage.mkdir(parents=True)

    stale = "def f():\n    return list(df.iteritems())\n"
    revised = "def f():\n    return list(df.items())\n"
    ds_id = "org/x"

    # corpus staging already holds the REVISED content (no DB row knows it)
    gh._atomic_write_jsonl(
        gh._corpus_staging_path(out, ds_id, "sha1"),
        [{"source_dataset": ds_id, "full_code": revised, "sha": "sha1", "harvested_at": "t"}],
    )
    # the quarantine slot holds the stale original for the same (ds, sha)
    gh._atomic_write_jsonl(
        gh._corpus_staging_path(out, ds_id, "sha1").parent / "quarantine"
        / f"{gh._staging_stem(ds_id)}@sha1.jsonl",
        [{"source_dataset": ds_id, "full_code": stale, "sha": "sha1", "harvested_at": "t"}],
    )

    db = gh.HarvesterStateDB(str(tmp / "state.db"))
    old = sys.gettrace()
    sys.settrace(tracer)
    try:
        summary = gh.revise_category(cat, {"output_dir": str(out), "eval_holdout_ratio": 0.25}, db)
    finally:
        sys.settrace(old)
    print("  summary:", {k: summary[k] for k in ("revised_records", "revision_failed")})
    print("  line 2795 executed:", bool(hits))
    db.close()
    shutil.rmtree(tmp, ignore_errors=True)
    return bool(hits)


if __name__ == "__main__":
    print("=== 2316 ===")
    r1 = probe_2316()
    print("=== 2354 ===")
    r2 = probe_2354()
    print("=== 2795 ===")
    r3 = probe_2795()
    print("\nSUMMARY reachable:", {"2316": r1, "2354": r2, "2795": r3})
