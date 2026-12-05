"""HARDEN-1 iter1 QAQC independent probe (QAQC-written, NOT the coder's tests).

Reproduces the materialization-boundary behaviors with a QAQC-constructed
fixture and different codes/datasets than tests/test_exclusion_durability.py:
  P1  retired+deferred+normal staging -> only normal materializes into
      train/eval/revised + presence; excluded staging bytes survive; ledgers
      unchanged; no content_index/canonical_owner claim for excluded content.
  P2  dedup-slot position: excluded exact-content duplicate staged FIRST;
      the normal record survives and owns split/presence/claims.
  P3  category scoping: retired in physics does not exclude chemistry
      (deferral variant too).
  P4  second compaction: every view byte-stable; state tables identical.
  P5  quarantine view UNCHANGED: a retired dataset's quarantine staging still
      materializes into quarantine.jsonl (judgment item, expected PASS).
  P6  empty ledgers: NEAR-2 variant pairing + exact dedup + idempotency.

Exit 0 = all probes hold. Prints one line per probe.
"""
import json
import shutil
import sys
import tempfile
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO))

import gemma_dataset_harvester as gh
from gemma_dataset_harvester import HarvesterStateDB

BY = "QAQC probe (independent)"
NOTE = "HARDEN-1 iter1 qaqc probe"


def rec(code, ds):
    return {"source_dataset": ds, "full_code": code, "sha": "probe1",
            "harvested_at": "2026-12-01T00:00:00+00:00"}


def stage(out, ds, sha, rows):
    d = out / "staging"
    d.mkdir(parents=True, exist_ok=True)
    p = d / f"{gh._staging_stem(ds)}@{sha}.jsonl"
    gh._atomic_write_jsonl(p, rows)
    return p


def qstage(out, ds, sha, rows):
    d = out / "staging" / "quarantine"
    d.mkdir(parents=True, exist_ok=True)
    p = d / f"{gh._staging_stem(ds)}@{sha}.jsonl"
    gh._atomic_write_jsonl(p, rows)
    return p


def rd(p):
    return gh._read_jsonl(p) if Path(p).exists() else []


def presence(db, cat):
    return db.conn.execute(
        "SELECT content_sha256, first_source_dataset FROM content_category"
        " WHERE category=? ORDER BY content_sha256", (cat,)).fetchall()


def dump(db, t):
    return sorted(db.conn.execute(f"SELECT * FROM {t}").fetchall())


root = Path(tempfile.mkdtemp(prefix="harden1_qa_probe_"))
results = []

# ---------------- P1: retired + deferred + normal
A = "def probe_one(x):\n    return x * 2\n"
B = "def probe_two(x):\n    return x * 3\n"
C = "def probe_three(x):\n    return x * 4\n"
out = root / "python"
p1 = stage(out, "acme/gone", "s1", [rec(A, "acme/gone")])
p2 = stage(out, "acme/wait", "s1", [rec(B, "acme/wait")])
p3 = stage(out, "acme/keep", "s1", [rec(C, "acme/keep")])
before_bytes = {p: p.read_bytes() for p in (p1, p2, p3)}
db = HarvesterStateDB(str(root / "state.db"))
db.set_retired_source("acme/gone", "python", "s1", 1, 0, BY, NOTE)
db.set_deferred_source("acme/wait", "python", "s1", 1, 0, "python/deferred/acme_wait@s1.jsonl",
                       "0" * 64, 128, None, BY, NOTE, "2026-12-01T00:00:00+00:00",
                       gh.DEFER_STATUS_PENDING)
led_before = (dump(db, "retired_sources"), dump(db, "deferred_sources"))
gh._compact_category(out, "python", db, 0.25)
mat = rd(out / "train.jsonl") + rd(out / "eval.jsonl")
ok1 = ([r["source_dataset"] for r in mat] == ["acme/keep"]
       and rd(out / "revised.jsonl") == []
       and presence(db, "python") == [(gh._record_content_sha(rec(C, "acme/keep")), "acme/keep")]
       and all(p.read_bytes() == before_bytes[p] for p in (p1, p2, p3))
       and db.lookup_content(gh._content_sha256(A)) is None
       and db.lookup_content(gh._content_sha256(B)) is None
       and db.lookup_canonical_owner(gh._canonical_content_key(A)) is None
       and db.lookup_canonical_owner(gh._canonical_content_key(B)) is None
       and (dump(db, "retired_sources"), dump(db, "deferred_sources")) == led_before)
results.append(("P1 retired+deferred+normal -> only normal materializes", ok1))

# ---------------- P2: excluded duplicate staged first must not take the slot
out2 = root / "py2"
stage(out2, "acme/keep", "s1", [rec(A, "acme/gone"), rec(A, "acme/keep")])
db2 = HarvesterStateDB(str(root / "state2.db"))
db2.set_retired_source("acme/gone", "python", "s1", 1, 0, BY, NOTE)
gh._compact_category(out2, "python", db2, 0.25)
mat2 = rd(out2 / "train.jsonl") + rd(out2 / "eval.jsonl")
ok2 = (len(mat2) == 1 and mat2[0]["source_dataset"] == "acme/keep"
       and db2.lookup_content(gh._content_sha256(A))["first_source_dataset"] == "acme/keep"
       and db2.lookup_canonical_owner(gh._canonical_content_key(A)) == gh._content_sha256(A)
       and presence(db2, "python") == [(gh._content_sha256(A), "acme/keep")])
results.append(("P2 excluded first-seen duplicate does not consume the slot", ok2))

# ---------------- P3: category scoping (retire + defer variants)
db3 = HarvesterStateDB(str(root / "state3.db"))
outp, outc = root / "physics", root / "chemistry"
stage(outp, "acme/duo", "s1", [rec(A, "acme/duo")])
stage(outc, "acme/duo", "s1", [rec(B, "acme/duo")])
db3.set_retired_source("acme/duo", "physics", "s1", 1, 0, BY, NOTE)
gh._compact_category(outp, "physics", db3, 0.25)
gh._compact_category(outc, "chemistry", db3, 0.25)
ok3a = (rd(outp / "train.jsonl") + rd(outp / "eval.jsonl") == []
        and [r["source_dataset"] for r in rd(outc / "train.jsonl") + rd(outc / "eval.jsonl")] == ["acme/duo"])
outp2, outc2 = root / "phys2", root / "chem2"
stage(outp2, "acme/due", "s1", [rec(A, "acme/due")])
stage(outc2, "acme/due", "s1", [rec(B, "acme/due")])
db3.set_deferred_source("acme/due", "physics", "s1", 1, 0, "p2", "1" * 64, 8, None, BY, NOTE,
                        "2026-12-01T00:00:00+00:00", gh.DEFER_STATUS_PENDING)
gh._compact_category(outp2, "physics", db3, 0.25)
gh._compact_category(outc2, "chemistry", db3, 0.25)
ok3b = (rd(outp2 / "train.jsonl") + rd(outp2 / "eval.jsonl") == []
        and len(rd(outc2 / "train.jsonl") + rd(outc2 / "eval.jsonl")) == 1)
results.append(("P3 scoping: physics exclusion does not touch chemistry (retire+defer)", ok3a and ok3b))

# ---------------- P4: second compaction byte-stable
snap = {n: (out / n).read_bytes() for n in ("train.jsonl", "eval.jsonl", "revised.jsonl", "quarantine.jsonl")}
pres1, led1 = presence(db, "python"), (dump(db, "retired_sources"), dump(db, "deferred_sources"))
own1, idx1, stg1 = dump(db, "canonical_owner"), dump(db, "content_index"), (p1.read_bytes(), p2.read_bytes(), p3.read_bytes())
gh._compact_category(out, "python", db, 0.25)
ok4 = (all((out / n).read_bytes() == b for n, b in snap.items())
       and presence(db, "python") == pres1
       and (dump(db, "retired_sources"), dump(db, "deferred_sources")) == led1
       and dump(db, "canonical_owner") == own1 and dump(db, "content_index") == idx1
       and (p1.read_bytes(), p2.read_bytes(), p3.read_bytes()) == stg1)
results.append(("P4 second compaction byte-stable (views/presence/ledgers/claims/staging)", ok4))

# ---------------- P5: quarantine view unchanged for an excluded dataset
qstage(out, "acme/gone", "s1", [rec(A, "acme/gone")])
gh._compact_category(out, "python", db, 0.25)
qrows = rd(out / "quarantine.jsonl")
ok5 = any(r.get("source_dataset") == "acme/gone" for r in qrows)
results.append(("P5 quarantine view still materializes the excluded dataset (unchanged)", ok5))

# ---------------- P6: empty ledgers keep NEAR-2 + exact dedup + idempotency
out6 = root / "py6"
variant = "\n\n" + C  # same canonical key as C
stage(out6, "acme/u1", "s1", [rec(C, "acme/u1"), rec(variant, "acme/u2"), rec(B, "acme/u3"), rec(B, "acme/u4")])
db6 = HarvesterStateDB(str(root / "state6.db"))
gh._compact_category(out6, "python", db6, 0.25)
m6 = rd(out6 / "train.jsonl") + rd(out6 / "eval.jsonl")
sides = {r["full_code"]: ("train" if r in rd(out6 / "train.jsonl") else "eval") for r in m6}
b6 = ((out6 / "train.jsonl").read_bytes(), (out6 / "eval.jsonl").read_bytes())
gh._compact_category(out6, "python", db6, 0.25)
ok6 = (len(m6) == 3 and sides[C] == sides[variant]
       and db6.lookup_canonical_owner(gh._canonical_content_key(C)) == gh._content_sha256(C)
       and (out6 / "train.jsonl").read_bytes() == b6[0]
       and (out6 / "eval.jsonl").read_bytes() == b6[1])
results.append(("P6 empty ledgers: NEAR-2 pairing + dedup collapse + idempotent", ok6))

db.close(); db2.close(); db3.close(); db6.close()
shutil.rmtree(root, ignore_errors=True)

for name, ok in results:
    print(("PASS  " if ok else "FAIL  ") + name)
print("PROBE OVERALL:", "PASS" if all(ok for _, ok in results) else "FAIL")
sys.exit(0 if all(ok for _, ok in results) else 1)
