"""QAQC R-2 iteration 2 independent verification (verifier-written; no source edits).

Verifies the F-1 rework (injective staging stems) and scrutinises the extra
orphan re-home policy:

  (x) three ids sharing one sanitized prefix, interleaved harvests + sha bumps
  (y) adversarial/unicode ids -> distinct stems, Windows-safe names, sha parsing
  (z) source-level: staging filename construction only through the shared helpers
  (w) purge glob is anchored at '<stem>@' -> prefix-of-prefix sibling cannot match
  (ra) orphan rename case: content preserved, then purgeable/versioned normally
  (rb) orphan merge case: target authoritative, unique orphan content kept once
  (rc) orphan carrying an OLD sha vs a live newer version -> must NOT resurrect
  (rc2) conservative variant: authorized replacement missing -> content kept
  (rd) mixed-source orphan (first-record attribution) -> harm assessment
  (re) unattributable file (empty / torn first line) -> untouched, no crash
  (rf) ordering: migrate -> reconcile -> compaction at category start
Run: python qa_qc/reports/R-2_iter2_verify.py
"""
import hashlib
import json
import re
import sys
import tempfile
from dataclasses import dataclass
from pathlib import Path
from typing import Optional

REPO = str(Path(__file__).resolve().parents[2])
sys.path.insert(0, REPO)

import gemma_dataset_harvester as gh  # noqa: E402

FAILS = []
NOTES = []


def check(name, cond, detail=""):
    print(f"[{'PASS' if cond else 'FAIL'}] {name}" + (f": {detail}" if detail else ""))
    if not cond:
        FAILS.append(f"{name}: {detail}")
    return cond


def note(msg):
    NOTES.append(msg)
    print(f"[NOTE] {msg}")


QA_MAP = {
    "accept": True,
    "reason": "instruction/code pairs",
    "header_col": "prompt",
    "target_col": "solution",
    "test_col": None,
    "is_raw_code_file": False,
}
CODE_A = 'def add(a: int, b: int) -> int:\n    """Add."""\n    return a + b'
CODE_B = 'def sub(a: int, b: int) -> int:\n    """Sub."""\n    return a - b'
CODE_C = 'def mul(a: int, b: int) -> int:\n    """Mul."""\n    return a * b'
CODE_D = 'def div(a: int, b: int) -> int:\n    """Div."""\n    return a // b'
CODE_E = 'def neg(a: int) -> int:\n    """Neg."""\n    return -a'
CODE_F = 'def pos(a: int) -> int:\n    """Pos."""\n    return +a'


def sha(code):
    return hashlib.sha256(code.encode("utf-8")).hexdigest()


@dataclass
class DS:
    id: str
    sha: Optional[str] = "sha1"
    last_modified: str = "2026-01-01"
    gated: bool = False


class API:
    def __init__(self, items):
        self.items = items

    def list_datasets(self, search=None, sort=None, limit=None):
        return self.items if sort == "downloads" else []


def cfg(tmp, tag, ratio=0.25):
    return {
        "top_k": 10,
        "max_samples_per_dataset": 50,
        "eval_holdout_ratio": ratio,
        "output_dir": str(tmp / f"out-{tag}"),
        "local_llm": {"model": "m", "base_url": "http://127.0.0.1:9/v1", "api_key": "k"},
    }


def rows(*codes, header="h"):
    return [{"prompt": f"{header} {i}", "solution": c} for i, c in enumerate(codes)]


def run(c, db, category, streams, items=None):
    orig = gh.ask_gemma_schema_map
    gh.ask_gemma_schema_map = lambda **kw: dict(QA_MAP)
    try:
        api = API(items if items is not None else [DS(k) for k in streams])
        return gh.harvest_category(
            category,
            {"search_query": "q", "modality": "text"},
            c,
            api,
            db,
            dataset_loader=lambda ds_id, split="train", streaming=True: iter(list(streams[ds_id])),
        )
    finally:
        gh.ask_gemma_schema_map = orig


def read(path):
    p = Path(path)
    if not p.exists():
        return []
    return [json.loads(line) for line in p.read_text(encoding="utf-8").splitlines() if line.strip()]


def materialized(out_dir):
    recs = []
    for name in ("train.jsonl", "eval.jsonl", "quarantine.jsonl"):
        recs += read(Path(out_dir) / name)
    return recs


def staging_names(out_dir, quarantine=False):
    sub = Path(out_dir) / "staging" / ("quarantine" if quarantine else "")
    return sorted(p.name for p in sub.glob("*.jsonl")) if sub.exists() else []


def corpus_codes(out_dir):
    return {sha(r["full_code"]) for r in materialized(out_dir) if "quarantine" not in r.get("__f", "")} if False else {
        sha(r["full_code"]) for r in read(Path(out_dir) / "train.jsonl") + read(Path(out_dir) / "eval.jsonl")
    }


def main():
    tmp = Path(tempfile.mkdtemp(prefix="r2qa2_", dir=str(tempfile.gettempdir())))
    print(f"scratch: {tmp}\n")

    # ---------------- (x) three ids sharing one sanitized prefix
    ids = ["org_a/model", "org/a_model", "org/a model"]
    prefixes = {gh._sanitize_dataset_id(i) for i in ids}
    stems = {gh._staging_stem(i) for i in ids}
    check(
        "(x) three distinct ids share one sanitized prefix but have three distinct stems",
        len(prefixes) == 1 and len(stems) == 3,
        f"prefixes={prefixes} stems={sorted(stems)}",
    )
    db = gh.HarvesterStateDB(str(tmp / "x.db"))
    c = cfg(tmp, "x")
    out = tmp / "out-x" / "python"
    codes = [CODE_A, CODE_B, CODE_C]
    streams = {i: rows(cd) for i, cd in zip(ids, codes)}
    items = [DS(i, f"sha{i[-1]}", "2026-01-01") for i in ids]
    run(c, db, "python", streams, items=items)
    check(
        "(x) run 1: three contents materialized, three staging files",
        corpus_codes(out) == {sha(x) for x in codes} and len(staging_names(out)) == 3,
        f"corpus={len(corpus_codes(out))} staging={staging_names(out)}",
    )
    # interleaved sha bumps: bump ids[0], then ids[2], leave ids[1] alone
    streams[ids[0]] = rows(CODE_D)
    run(c, db, "python", {ids[0]: streams[ids[0]]}, items=[DS(ids[0], "shaX", "2026-02-01")])
    streams[ids[2]] = rows(CODE_E)
    run(c, db, "python", {ids[2]: streams[ids[2]]}, items=[DS(ids[2], "shaY", "2026-03-01")])
    expect = {sha(CODE_D), sha(CODE_B), sha(CODE_E)}
    rows_db = {r[0]: (r[1], r[2]) for r in db.conn.execute(
        "SELECT dataset_id, status, records_saved FROM harvested_datasets").fetchall()}
    check(
        "(x) interleaved sha bumps purge strictly per dataset; all three datasets persist",
        corpus_codes(out) == expect
        and rows_db == {ids[0]: ("HARVESTED", 1), ids[1]: ("HARVESTED", 1), ids[2]: ("HARVESTED", 1)}
        and len(staging_names(out)) == 3,
        f"corpus_codes_ok={corpus_codes(out) == expect} rows={rows_db} staging={staging_names(out)}",
    )
    db.close()

    # ---------------- (y) adversarial / unicode ids
    adv_ids = ['org/模型', "org/a b", "org/a@b", "ORG/A_MODEL", "org/a_model", "org/a-b", "org/a.b",
               'org/x:y*z?"<>|', "org/..", "org/._", "CON", "org/nul"]
    adv_stems = [gh._staging_stem(i) for i in adv_ids]
    weird_chars = set("@/\\:*?\"<>| ")
    check(
        "(y) stems are injective for adversarial/unicode ids and Windows-safe",
        len(set(adv_stems)) == len(adv_ids)
        and all(not (set(s) & weird_chars) and ".." not in s and s.strip() for s in adv_stems),
        f"distinct={len(set(adv_stems))}/{len(adv_ids)}",
    )
    # sha extraction must not be confused by the stem
    name = f"{gh._staging_stem('org/a@b')}@sha1.jsonl"
    check(
        "(y) _staging_sha_key_from_name parses @-containing ids correctly",
        gh._staging_sha_key_from_name(name) == "sha1",
        f"name={name} -> {gh._staging_sha_key_from_name(name)}",
    )
    # an end-to-end harvest of a unicode id on this filesystem
    db = gh.HarvesterStateDB(str(tmp / "y.db"))
    yc = cfg(tmp, "y")
    run(yc, db, "python", {"org/模型": rows(CODE_A)}, items=[DS("org/模型", "s1")])
    check(
        "(y) unicode dataset id stages + materializes cleanly",
        len(staging_names(tmp / "out-y" / "python")) == 1
        and sha(CODE_A) in corpus_codes(tmp / "out-y" / "python"),
        f"staging={staging_names(tmp / 'out-y' / 'python')}",
    )
    db.close()

    # ---------------- (z) source-level construction audit
    src = (Path(REPO) / "gemma_dataset_harvester.py").read_text(encoding="utf-8")
    lines = src.splitlines()
    sanitize_sites = [
        (i + 1, l.strip()) for i, l in enumerate(lines)
        if "_sanitize_dataset_id(" in l and not l.strip().startswith(("#", "def "))
    ]
    at_sites = [
        (i + 1, l.strip()) for i, l in enumerate(lines)
        if re.search(r"@\{|@\"|'@'|\"@\"", l) and ("jsonl" in l or "glob" in l or "staging" in l)
    ]
    allowed_sanitize = {i for i, _ in sanitize_sites if 835 <= i <= 846}  # _staging_stem body
    check(
        "(z) _sanitize_dataset_id is called only inside _staging_stem",
        {i for i, _ in sanitize_sites} <= allowed_sanitize and len(sanitize_sites) == 1,
        f"call_sites={sanitize_sites}",
    )
    allowed_at = {"_corpus_staging_path", "_quarantine_staging_path", "_purge_superseded_staging",
                  "_reconcile_staging_versions", "_staging_sha_key_from_name"}
    offenders = []
    current = None
    for line in lines:
        m = re.match(r"def (\w+)", line)
        if m:
            current = m.group(1)
        if re.search(r"@\{|'@'|\"@\"", line) and ("jsonl" in line or "glob" in line):
            if current not in allowed_at:
                offenders.append((current, line.strip()))
    check(
        "(z) every staging-filename '@' construction lives in an allowed helper",
        not offenders,
        f"offenders={offenders} at_sites={[s for s in at_sites if 'def ' not in s[1]][:8]}",
    )

    # ---------------- (w) purge glob anchoring (prefix-of-prefix)
    db = gh.HarvesterStateDB(str(tmp / "w.db"))
    wc = cfg(tmp, "w")
    run(wc, db, "python", {"org/w": rows(CODE_A)}, items=[DS("org/w", "shaW")])
    wout = tmp / "out-w" / "python"
    stem = gh._staging_stem("org/w")
    sibling1 = wout / "staging" / f"{stem}0@shaW.jsonl"          # one char longer stem
    sibling2 = wout / "staging" / f"{stem}_x@shaW.jsonl"
    sibling1.write_text(json.dumps({"domain": "python", "header": "h", "full_code": CODE_B,
                                    "unit_tests": [], "source_dataset": "org/w2", "sha": "s",
                                    "harvested_at": "2026-01-01T00:00:00+00:00"}) + "\n", encoding="utf-8")
    sibling2.write_text(json.dumps({"domain": "python", "header": "h", "full_code": CODE_C,
                                   "unit_tests": [], "source_dataset": "org/w3", "sha": "s",
                                   "harvested_at": "2026-01-01T00:00:00+00:00"}) + "\n", encoding="utf-8")
    gh._purge_superseded_staging(wout, "org/w", "shaW2")
    check(
        "(w) purge glob '<stem>@*' cannot match a prefix-of-prefix sibling stem",
        sibling1.exists() and sibling2.exists() and not (wout / "staging" / f"{stem}@shaW.jsonl").exists(),
        f"staging_after_purge={staging_names(wout)}",
    )
    # clean the synthetic siblings so they cannot confuse later checks in this dir
    sibling1.unlink()
    sibling2.unlink()
    db.close()

    # ---------------- (ra) orphan rename case
    db = gh.HarvesterStateDB(str(tmp / "ra.db"))
    rac = cfg(tmp, "ra")
    rout = tmp / "out-ra" / "python"
    run(rac, db, "python", {"org/ds": rows(CODE_A)}, items=[DS("org/ds", "sha1")])
    old = rout / "staging" / f"{gh._sanitize_dataset_id('org/other')}@shaX.jsonl"  # iter-1 era name
    old.write_text(json.dumps({"domain": "python", "header": "h", "full_code": CODE_E, "unit_tests": [],
                               "source_dataset": "org/other", "sha": "shaX",
                               "harvested_at": "2026-01-01T00:00:00+00:00"}) + "\n", encoding="utf-8")
    run(rac, db, "python", {"org/ds": rows(CODE_B)}, items=[DS("org/ds", "sha2", "2026-02-01")])
    check(
        "(ra) orphan re-homed onto the injective stem, content preserved",
        not old.exists()
        and f"{gh._staging_stem('org/other')}@shaX.jsonl" in staging_names(rout)
        and sha(CODE_E) in corpus_codes(rout),
        f"staging={staging_names(rout)} corpus_has_E={sha(CODE_E) in corpus_codes(rout)}",
    )
    # now the dataset is normally versioned: an upstream bump purges its old staging
    run(rac, db, "python", {"org/other": rows(CODE_F)}, items=[DS("org/other", "shaY", "2026-03-01")])
    check(
        "(ra) after re-homing the dataset is purgeable/versioned normally",
        f"{gh._staging_stem('org/other')}@shaY.jsonl" in staging_names(rout)
        and f"{gh._staging_stem('org/other')}@shaX.jsonl" not in staging_names(rout)
        and sha(CODE_E) not in corpus_codes(rout) and sha(CODE_F) in corpus_codes(rout),
        f"staging={staging_names(rout)}",
    )
    db.close()

    # ---------------- (rb) orphan merge case, target authoritative
    db = gh.HarvesterStateDB(str(tmp / "rb.db"))
    rbc = cfg(tmp, "rb")
    rbout = tmp / "out-rb" / "python"
    run(rbc, db, "python", {"org/ds": rows(CODE_A, header="TARGET")}, items=[DS("org/ds", "sha1")])
    target = rbout / "staging" / f"{gh._staging_stem('org/ds')}@sha1.jsonl"
    dup = json.loads(target.read_text(encoding="utf-8").splitlines()[0])
    dup["header"] = "ORPHAN"  # same content, orphan's copy must lose
    extra = {"domain": "python", "header": "h", "full_code": CODE_F, "unit_tests": [],
             "source_dataset": "org/ds", "sha": "sha1", "harvested_at": "2026-01-01T00:00:00+00:00"}
    oldorm = rbout / "staging" / f"{gh._sanitize_dataset_id('org/ds')}@sha1.jsonl"
    oldorm.write_text(json.dumps(dup) + "\n" + json.dumps(extra) + "\n", encoding="utf-8")
    run(rbc, db, "python", {"org/ds": rows(CODE_A, header="TARGET")}, items=[DS("org/ds", "sha1")])
    merged = [r for r in read(target)]
    check(
        "(rb) merge keeps target's copy authoritative, keeps unique orphan content once, orphan gone",
        not oldorm.exists()
        and sum(1 for r in merged if sha(r["full_code"]) == sha(CODE_A)) == 1
        and all(r["header"] != "ORPHAN" for r in merged)
        and sha(CODE_F) in {sha(r["full_code"]) for r in merged}
        and staging_names(rbout) == [f"{gh._staging_stem('org/ds')}@sha1.jsonl"],
        f"merged={[(r['header'], r['full_code'][:12]) for r in merged]} staging={staging_names(rbout)}",
    )
    check(
        "(rb) materialized corpus shows the deduped result",
        len([1 for r in materialized(rbout) if sha(r["full_code"]) == sha(CODE_A)]) == 1
        and len(materialized(rbout)) == 2,
        f"corpus={[(r['header'], r['full_code'][:12]) for r in materialized(rbout)]}",
    )
    db.close()

    # ---------------- (rc) re-home must not resurrect superseded content
    db = gh.HarvesterStateDB(str(tmp / "rc.db"))
    rcc = cfg(tmp, "rc")
    rcout = tmp / "out-rc" / "python"
    # current version sha-new with CODE_B, staged under the injective stem
    run(rcc, db, "python", {"org/ds": rows(CODE_B)}, items=[DS("org/ds", "sha-new", "2026-02-01")])
    # iter-1-era orphan carrying the OLD version's content at the old sha
    oldname = rcout / "staging" / f"{gh._sanitize_dataset_id('org/ds')}@sha-old.jsonl"
    oldname.write_text(json.dumps({"domain": "python", "header": "h", "full_code": CODE_A, "unit_tests": [],
                                   "source_dataset": "org/ds", "sha": "sha-old",
                                   "harvested_at": "2026-01-01T00:00:00+00:00"}) + "\n", encoding="utf-8")
    run(rcc, db, "python", {}, items=[])  # reconciliation + compaction only
    check(
        "(rc) superseded-sha orphan is re-homed then purged: no stale resurrection",
        sha(CODE_A) not in corpus_codes(rcout) and sha(CODE_B) in corpus_codes(rcout)
        and staging_names(rcout) == [f"{gh._staging_stem('org/ds')}@sha-new.jsonl"],
        f"corpus={[r['full_code'][:12] for r in materialized(rcout)]} staging={staging_names(rcout)}",
    )
    db.close()

    # ---------------- (rc2) conservative: authorized replacement missing
    db = gh.HarvesterStateDB(str(tmp / "rc2.db"))
    rc2 = cfg(tmp, "rc2")
    rc2out = tmp / "out-rc2" / "python"
    (rc2out / "staging").mkdir(parents=True)
    db.record_result("org/ds", "python", "downloads", "sha-new", "2026-02-01", "HARVESTED", records_saved=1)
    orphan = rc2out / "staging" / f"{gh._sanitize_dataset_id('org/ds')}@sha-old.jsonl"
    orphan.write_text(json.dumps({"domain": "python", "header": "h", "full_code": CODE_A, "unit_tests": [],
                                  "source_dataset": "org/ds", "sha": "sha-old",
                                  "harvested_at": "2026-01-01T00:00:00+00:00"}) + "\n", encoding="utf-8")
    run(rc2, db, "python", {}, items=[])
    check(
        "(rc2) no authorized replacement on disk -> re-homed content kept (conservative, no loss)",
        sha(CODE_A) in corpus_codes(rc2out)
        and staging_names(rc2out) == [f"{gh._staging_stem('org/ds')}@sha-old.jsonl"],
        f"staging={staging_names(rc2out)} corpus={[r['full_code'][:12] for r in materialized(rc2out)]}",
    )
    db.close()

    # ---------------- (rd) mixed-source orphan attribution
    db = gh.HarvesterStateDB(str(tmp / "rd.db"))
    rdc = cfg(tmp, "rd")
    rdout = tmp / "out-rd" / "python"
    (rdout / "staging").mkdir(parents=True)
    db.record_result("org/one", "python", "downloads", "s1", "2026-01-01", "HARVESTED", records_saved=1)
    db.record_result("org/two", "python", "downloads", "s2", "2026-01-01", "HARVESTED", records_saved=1)
    mixed = rdout / "staging" / f"{gh._sanitize_dataset_id('org/one')}@s1.jsonl"
    mixed.write_text(
        json.dumps({"domain": "python", "header": "h", "full_code": CODE_A, "unit_tests": [],
                    "source_dataset": "org/one", "sha": "s1", "harvested_at": "2026-01-01T00:00:00+00:00"}) + "\n"
        + json.dumps({"domain": "python", "header": "h", "full_code": CODE_B, "unit_tests": [],
                      "source_dataset": "org/two", "sha": "s2", "harvested_at": "2026-01-01T00:00:00+00:00"}) + "\n",
        encoding="utf-8")
    run(rdc, db, "python", {}, items=[])
    files = staging_names(rdout)
    note(f"(rd) mixed orphan re-homed by first record -> staging={files}")
    check(
        "(rd) mixed orphan is attributed by its first record (documented edge)",
        files == [f"{gh._staging_stem('org/one')}@s1.jsonl"],
        f"staging={files}",
    )
    # harm: purge of the attributed dataset deletes the other dataset's content
    run(rdc, db, "python", {"org/one": rows(CODE_C)}, items=[DS("org/one", "s1-new", "2026-02-01")])
    two_row = db.dataset_row("org/two", "python")
    note(
        f"(rd) after org/one version bump: org/two content materialized={sha(CODE_B) in corpus_codes(rdout)}, "
        f"org/two row={two_row['status']}@{two_row['sha']}, needs_harvest={db.needs_harvest('org/two', 'python', 's2', '2026-01-01')}"
    )
    db.close()

    # ---------------- (re) unattributable files
    db = gh.HarvesterStateDB(str(tmp / "re.db"))
    rec = cfg(tmp, "re")
    reout = tmp / "out-re" / "python"
    run(rec, db, "python", {"org/ds": rows(CODE_A)}, items=[DS("org/ds", "s1")])
    empty = reout / "staging" / "orphanempty@sha.jsonl"
    empty.write_text("", encoding="utf-8")
    torn = reout / "staging" / "orphantorn@sha.jsonl"
    torn.write_text('{"torn": \n' + json.dumps({"domain": "python", "header": "h", "full_code": CODE_B,
                                                "unit_tests": [], "source_dataset": "org/x", "sha": "s2",
                                                "harvested_at": "2026-01-01T00:00:00+00:00"}) + "\n",
                    encoding="utf-8")
    crashed = False
    try:
        run(rec, db, "python", {}, items=[])
    except Exception:
        crashed = True
    check(
        "(re) unattributable files (empty / torn first line) are left untouched, no crash",
        not crashed and empty.exists() and torn.exists(),
        f"crashed={crashed} staging={staging_names(reout)}",
    )
    note(
        f"(re) torn-first-line file is materialized by compaction but never purgeable "
        f"(corpus_has_B={sha(CODE_B) in corpus_codes(reout)}) -- external-corruption-only channel"
    )
    empty.unlink()
    torn.unlink()
    db.close()

    # ---------------- (rf) ordering: migrate -> reconcile -> compact at category start
    db = gh.HarvesterStateDB(str(tmp / "rf.db"))
    rfc = cfg(tmp, "rf")
    order = []
    real = (gh._migrate_legacy_tree, gh._reconcile_staging_versions, gh._compact_category)

    def wrap(fn, tag):
        def inner(*a, **kw):
            order.append(tag)
            return fn(*a, **kw)
        return inner

    gh._migrate_legacy_tree = wrap(real[0], "migrate")
    gh._reconcile_staging_versions = wrap(real[1], "reconcile")
    gh._compact_category = wrap(real[2], "compact")
    try:
        run(rfc, db, "python", {"org/o": rows(CODE_A)}, items=[DS("org/o", "s1")])
    finally:
        gh._migrate_legacy_tree, gh._reconcile_staging_versions, gh._compact_category = real
    check(
        "(rf) category start order is migrate -> reconcile -> compaction (then end compaction)",
        order[:3] == ["migrate", "reconcile", "compact"] and order[-1] == "compact",
        f"order={order}",
    )
    db.close()

    # ================= (s) iteration-1 accepted surface, re-checked on iter-2 code
    # (s1) P7 zero-stale end-to-end
    db = gh.HarvesterStateDB(str(tmp / "s1.db"))
    sc = cfg(tmp, "s1")
    v1 = 'def area(r):\n    """v1"""\n    return r'
    v2 = 'def area(r):\n    """v2"""\n    return r * r'
    run(sc, db, "python", {"org/s": [{"prompt": "p", "solution": v1}]}, items=[DS("org/s", "sha1")])
    run(sc, db, "python", {"org/s": [{"prompt": "p", "solution": v2}]}, items=[DS("org/s", "sha2", "2026-02-01")])
    recs = materialized(tmp / "out-s1" / "python")
    check(
        "(s1) P7 end-to-end still green: zero stale-v1 rows, sha stamp present",
        [r["full_code"] for r in recs] == [v2] and all(r.get("sha") == "sha2" for r in recs),
        f"corpus={[r['full_code'][:12] for r in recs]}",
    )
    db.close()

    # (s2) phantom presence still impossible (write failure -> no claim -> retry writes)
    db = gh.HarvesterStateDB(str(tmp / "s2.db"))
    s2c = cfg(tmp, "s2")
    real_dumps = gh.json.dumps

    def exploding_dumps(obj, *a, **kw):
        if isinstance(obj, dict) and obj.get("full_code") == CODE_E:
            raise OSError("simulated disk failure")
        return real_dumps(obj, *a, **kw)

    gh.json.dumps = exploding_dumps
    try:
        run(s2c, db, "python", {"org/f": rows(CODE_E)}, items=[DS("org/f", "s1")])
    except OSError:
        pass
    finally:
        gh.json.dumps = real_dumps
    presence_after_fail = db.lookup_category_occurrence(sha(CODE_E), "python")
    run(s2c, db, "python", {"org/f": rows(CODE_E)}, items=[DS("org/f", "s1")])
    check(
        "(s2) injected write failure leaves no presence row; retry writes the record",
        presence_after_fail is None and sha(CODE_E) in corpus_codes(tmp / "out-s2" / "python"),
        f"presence_after_fail={presence_after_fail}",
    )
    db.close()

    # (s3) legacy migration one-shot flag + dedup
    ld = tmp / "out-legacy2" / "python"
    ld.mkdir(parents=True)
    (ld / "train.jsonl").write_text(
        json.dumps({"domain": "python", "header": "", "full_code": CODE_A, "unit_tests": [],
                    "source_dataset": "org/l"}) + "\n" * 2, encoding="utf-8")
    db = gh.HarvesterStateDB(str(tmp / "s3.db"))
    db.record_result("org/l", "python", "downloads", "lsha", "2026-01-01", "HARVESTED", records_saved=1)
    s3c = cfg(tmp, "s3")
    s3c["output_dir"] = str(tmp / "out-legacy2")
    run(s3c, db, "python", {}, items=[])
    corpus_l = materialized(ld)
    flag = db.get_meta("legacy_tree_ingested:python")
    check(
        "(s3) legacy migration dedups duplicate lines, stamps sha, sets the one-shot flag",
        len(corpus_l) == 1 and corpus_l[0]["sha"] == "lsha" and flag is not None,
        f"records={len(corpus_l)} sha={corpus_l[0]['sha'] if corpus_l else None} flag={flag}",
    )
    db.close()

    # (s4) quarantine idempotency
    db = gh.HarvesterStateDB(str(tmp / "s4.db"))
    s4c = cfg(tmp, "s4")
    stale = "def legacy(df):\n    return list(df.iteritems())"
    qstreams = {"org/q": [{"prompt": "p", "solution": stale}]}
    run(s4c, db, "python", qstreams, items=[DS("org/q", "q1")])
    run(s4c, db, "python", qstreams, items=[DS("org/q", "q1")])
    run(s4c, db, "python", qstreams, items=[DS("org/q", "q2", "2026-02-01")])
    q_lines = len(read(tmp / "out-s4" / "python" / "quarantine.jsonl"))
    check("(s4) quarantine stays one line across re-runs and sha change", q_lines == 1, f"lines={q_lines}")
    db.close()

    # (s5) ratio flip never reshuffles claims
    db = gh.HarvesterStateDB(str(tmp / "s5.db"))
    s5c = cfg(tmp, "s5", ratio=1.0)
    run(s5c, db, "python", {"org/r": rows(CODE_A, CODE_B)})
    before = {sha(r["full_code"]): side for side in ("train", "eval") for r in read(tmp / "out-s5" / "python" / f"{side}.jsonl")}
    s5c["eval_holdout_ratio"] = 0.0
    run(s5c, db, "python", {"org/r": rows(CODE_A, CODE_B)}, items=[DS("org/r", "r2", "2026-02-01")])
    after = {sha(r["full_code"]): side for side in ("train", "eval") for r in read(tmp / "out-s5" / "python" / f"{side}.jsonl")}
    check(
        "(s5) ratio flip 1.0 -> 0.0 does not reshuffle claimed content",
        before == after and set(after.values()) == {"eval"},
        f"before={set(before.values())} after={set(after.values())}",
    )
    db.close()

    # (s6) user_version gating
    fresh = gh.HarvesterStateDB(str(tmp / "s6.db"))
    v = fresh.conn.execute("PRAGMA user_version").fetchone()[0]
    fresh.close()
    check("(s6) fresh DB is versioned (one-shot backfill stays gated)", v == gh.SCHEMA_VERSION, f"version={v}")

    # (s7) staging physicality + per-(dataset, sha) layout after a version bump
    db = gh.HarvesterStateDB(str(tmp / "s7.db"))
    s7c = cfg(tmp, "s7")
    s7out = tmp / "out-s7" / "python"
    run(s7c, db, "python", {"org/p": rows(CODE_A)}, items=[DS("org/p", "sha1")])
    run(s7c, db, "python", {"org/p": rows(CODE_C)}, items=[DS("org/p", "sha2", "2026-02-01")])
    names = staging_names(s7out)
    leftovers = [p.name for p in (s7out / "staging").glob("**/*") if p.name.endswith(".tmp")]
    check(
        "(s7) superseded staging replaced under the injective stem, no .tmp leftovers",
        names == [f"{gh._staging_stem('org/p')}@sha2.jsonl"] and not leftovers and corpus_codes(s7out) == {sha(CODE_C)},
        f"staging={names} tmp={leftovers}",
    )
    db.close()

    # (s8) compaction is still the dedup authority (duplicate line in the real stem file)
    db = gh.HarvesterStateDB(str(tmp / "s8.db"))
    s8c = cfg(tmp, "s8", ratio=0.0)
    s8out = tmp / "out-s8" / "python"
    run(s8c, db, "python", {"org/d": rows(CODE_A)}, items=[DS("org/d", "s1")])
    real_file = s8out / "staging" / f"{gh._staging_stem('org/d')}@s1.jsonl"
    with open(real_file, "a", encoding="utf-8") as fh:
        fh.write(json.dumps({"domain": "python", "header": "h", "full_code": CODE_A, "unit_tests": [],
                             "source_dataset": "org/d", "sha": "s1",
                             "harvested_at": "2026-01-01T00:00:00+00:00"}) + "\n")
    run(s8c, db, "python", {}, items=[])
    check(
        "(s8) duplicate staging line collapses in the materialized output",
        len(read(s8out / "train.jsonl")) + len(read(s8out / "eval.jsonl")) == 1
        and len(read(real_file)) == 2,
        f"materialized={len(read(s8out / 'train.jsonl')) + len(read(s8out / 'eval.jsonl'))} staging={len(read(real_file))}",
    )
    db.close()

    print()
    if NOTES:
        print(f"{len(NOTES)} note(s) recorded for the auditor.")
    print(f"FAILURES: {len(FAILS)}")
    for f in FAILS:
        print(f"  - {f}")
    return 1 if FAILS else 0


if __name__ == "__main__":
    sys.exit(main())