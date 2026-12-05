"""NEAR-2 regression tests: canonical-content split ownership.

Task: formatting variants of the same code (whitespace / indentation /
comment / blank-line differences) must land in the SAME split as the
first-seen owner of their canonical content key, without deleting or
merging any record and without touching `full_code`, the exact content
hash (`_content_sha256`) or the record schema.

Layers pinned here:
1. `_canonical_content_key` — pure tokenize-based key + whitespace-
   normalized fallback for non-Python / invalid text.
2. `HarvesterStateDB` schema v6 — the `canonical_owner` table
   (CREATE TABLE IF NOT EXISTS doubles as the v5 -> v6 migration) and
   the first-wins lookup/claim helpers.
3. `_compact_category` — split resolution through the canonical owner:
   variants follow their owner's claimed split; unique records keep
   their pre-change split; record counts are unchanged; exact-content
   dedup behavior is untouched; compaction is idempotent.
4. End-to-end: a synthetic corpus whose near-duplicate pairs straddle
   the train/eval boundary under the pre-NEAR-2 rule is unified by one
   compaction pass (zero cross-split pairs under the same-canonical-key
   notion).

Falsification note: every test in this file failed against the base
module (cb5d1ca) in a clean worktree — the key helper, the v6 table and
the owner-routing compaction did not exist there.
"""

import hashlib
import io
import re
import sqlite3
import sys
import tokenize
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import gemma_dataset_harvester as gh  # noqa: E402
from gemma_dataset_harvester import HarvesterStateDB  # noqa: E402

HOLDOUT_RATIO = 0.25

# A record and a formatting variant of the SAME code whose exact shas
# land in DIFFERENT splits at 0.25 (owner -> train, variant -> eval):
# under the pre-NEAR-2 rule this pair straddled train/eval — the exact
# leak shape measured on the production python corpus (NEAR-1).
CODE = "def add(a, b):\n    return a + b\n"
CODE_VARIANT = "  " + CODE  # leading-space formatting variant

OTHER = "x = 'a'\n"
OTHER_VARIANT = OTHER + "\n"  # blank-line formatting variant of OTHER

assert gh.is_eval_holdout({"full_code": CODE}, HOLDOUT_RATIO) is False
assert gh.is_eval_holdout({"full_code": CODE_VARIANT}, HOLDOUT_RATIO) is True
assert gh.is_eval_holdout({"full_code": OTHER}, HOLDOUT_RATIO) is False
assert gh.is_eval_holdout({"full_code": OTHER_VARIANT}, HOLDOUT_RATIO) is True


def _rec(code: str, dataset: str = "org/dup") -> dict:
    return {
        "source_dataset": dataset,
        "full_code": code,
        "sha": "sha1",
        "harvested_at": "2026-11-30T00:00:00+00:00",
    }


def _stage(out: Path, dataset_id: str, sha: str, records: list) -> None:
    staging = out / "staging"
    staging.mkdir(parents=True, exist_ok=True)
    gh._atomic_write_jsonl(
        staging / f"{gh._staging_stem(dataset_id)}@{sha}.jsonl", records
    )


def _read(path: Path) -> list:
    return gh._read_jsonl(path) if path.exists() else []


def _materialized(out: Path) -> tuple:
    return _read(out / "train.jsonl"), _read(out / "eval.jsonl")


# ========================= 1. _canonical_content_key


def test_canonical_key_whitespace_variants_equal():
    """Indentation, leading/trailing whitespace and CRLF variants of the
    same code map to ONE canonical key (INDENT/DEDENT/NL skipped)."""
    variants = [
        CODE,
        "def add(a, b):\n        return a + b\n",
        "def add(a, b):\n\treturn a + b\n",
        CODE_VARIANT,
        CODE.replace("\n", "   \n"),
        CODE.replace("\n", "\r\n"),
        "def add(a, b):\n\n\n    return a + b\n\n",
    ]
    keys = {gh._canonical_content_key(v) for v in variants}
    assert len(keys) == 1
    assert keys == {gh._canonical_content_key(CODE)}


def test_canonical_key_comment_variants_equal():
    """Comment-only differences never change the canonical key
    (COMMENT tokens are skipped; code tokens are preserved verbatim)."""
    assert (
        gh._canonical_content_key(CODE)
        == gh._canonical_content_key("# a comment\n" + CODE)
        == gh._canonical_content_key(CODE.replace("return a + b", "return a + b  # inline"))
        == gh._canonical_content_key(
            CODE.replace("return a + b\n", "return a + b\n# trailing comment\n")
        )
    )


def test_canonical_key_blank_line_variants_equal():
    """Blank-line additions/removals are NL noise: same key."""
    assert gh._canonical_content_key(CODE) == gh._canonical_content_key(
        "\n" + CODE + "\n\n\n"
    )


def test_canonical_key_string_content_difference_differs():
    """String contents are preserved: a different string literal is a
    different canonical key (tokenize never rewrites tok.string)."""
    assert gh._canonical_content_key("x = 'a'\n") != gh._canonical_content_key(
        "x = 'b'\n"
    )


def test_canonical_key_token_difference_differs():
    """A real token difference (renamed identifier, changed literal)
    always changes the key."""
    assert gh._canonical_content_key(CODE) != gh._canonical_content_key(
        CODE.replace("a + b", "a - b")
    )
    assert gh._canonical_content_key(CODE) != gh._canonical_content_key(
        CODE.replace("add", "sum")
    )


def test_canonical_key_non_python_prose_fallback_stable():
    """Tokenizer-hostile QA prose (unmatched quote) takes the documented
    fallback: the key is the sha256 of the whitespace-normalized text —
    pure and deterministic, and whitespace-variant prose shares the key."""
    prose = "What is the capital of   France?\nIt's Paris."
    expected = hashlib.sha256(
        re.sub(r"\s+", " ", prose).strip().encode("utf-8")
    ).hexdigest()
    assert gh._canonical_content_key(prose) == expected
    # whitespace-variant prose -> same fallback key
    variant = "What is the capital of France?\nIt's Paris."
    assert gh._canonical_content_key(variant) == expected


def test_canonical_key_prose_fallback_and_valid_python_token_path():
    """Interpreter-stability pin (NEAR-2 iteration 3, Python 3.11 CI):
    prose whose token stream carries a NON-WHITESPACE tokenize.ERRORTOKEN
    takes the documented whitespace-collapse fallback — on 3.12+ the same
    text RAISES (TokenError/SyntaxError) and reaches the fallback through
    the exception path, so the key must be identical on both. Valid
    Python never produces a non-whitespace ERRORTOKEN and must NOT take
    the fallback: its key is the token-stream hash, not the whitespace-
    normalized raw-text hash."""
    prose = "What is the capital of   France?\nIt's Paris."
    expected = hashlib.sha256(
        re.sub(r"\s+", " ", prose).strip().encode("utf-8")
    ).hexdigest()
    # fallback on both interpreters (3.11: ERRORTOKEN; 3.12+: raises)
    assert gh._canonical_content_key(prose) == expected
    variant = "What is the capital of France?\nIt's Paris."
    assert gh._canonical_content_key(variant) == expected

    # explicit pin of the fallback SIGNAL being one of exactly two shapes:
    # the tokenizer either RAISES (3.12+) or yields a non-whitespace
    # ERRORTOKEN (3.11) for this prose — never a clean token stream
    stream_errs = False
    try:
        for tok in tokenize.generate_tokens(io.StringIO(prose).readline):
            if tok.type == tokenize.ERRORTOKEN and tok.string.strip():
                stream_errs = True
                break
    except (tokenize.TokenError, SyntaxError, IndentationError):
        stream_errs = True
    assert stream_errs

    # valid Python takes the TOKEN path: not the whitespace-normalized
    # hash of its raw text, and formatting variants still share the key
    assert gh._canonical_content_key(CODE) != hashlib.sha256(
        re.sub(r"\s+", " ", CODE).strip().encode("utf-8")
    ).hexdigest()
    assert (
        gh._canonical_content_key(CODE)
        == gh._canonical_content_key("  " + CODE)
        == gh._canonical_content_key("# note\n" + CODE)
    )


def test_canonical_key_pure_and_idempotent():
    """Pure + deterministic: repeated calls return the identical key on
    both the tokenize path and the fallback path, with no global state."""
    for text in (CODE, CODE_VARIANT, "", "   \n\t  ", "def f(:\n  broken", "prose text"):
        assert gh._canonical_content_key(text) == gh._canonical_content_key(text)
    # invalid code (unterminated string) still yields a stable fallback key
    broken = "s = 'unterminated"
    assert gh._canonical_content_key(broken) == gh._canonical_content_key(broken)
    # and formatting-variant invalid text shares the fallback key
    assert gh._canonical_content_key(broken + "\n") == gh._canonical_content_key(broken)


# ========================= 2. schema v6 + canonical_owner helpers


def test_fresh_db_sets_current_schema_and_creates_canonical_owner(tmp_path):
    """Opening a fresh DB creates the canonical_owner table and stamps
    the current schema version (PRAGMA user_version). P0-3 (remediation
    report 2026-12-02) bumped the schema to v7 (license_decisions), the
    iter-2 audit (P0P1-2026-12-02_iter1 F3) to v8 (split_role_decisions),
    SRC-RETIRE-1 to v9 (retired_sources) and DEFER-UNVERIFIED-1 to v10
    (deferred_sources); the pin follows the constant."""
    assert gh.SCHEMA_VERSION == 10
    db = HarvesterStateDB(str(tmp_path / "state.db"))
    version = db.conn.execute("PRAGMA user_version").fetchone()[0]
    assert version == gh.SCHEMA_VERSION == 10
    tables = {
        row[0]
        for row in db.conn.execute("SELECT name FROM sqlite_master WHERE type='table'")
    }
    assert "canonical_owner" in tables
    db.close()


def test_migration_v5_to_v6_creates_canonical_owner(tmp_path):
    """A pre-NEAR-2 database at schema 5 is migrated in place: the table
    appears via CREATE TABLE IF NOT EXISTS and user_version bumps to 6;
    pre-existing rows are untouched."""
    db_path = str(tmp_path / "v5.db")
    conn = sqlite3.connect(db_path)
    conn.execute(
        "CREATE TABLE IF NOT EXISTS content_index ("
        " content_sha256 TEXT PRIMARY KEY, split TEXT NOT NULL,"
        " first_source_dataset TEXT NOT NULL, first_category TEXT NOT NULL,"
        " first_seen_at TEXT NOT NULL)"
    )
    conn.execute(
        "INSERT INTO content_index VALUES ('deadbeef', 'train', 'org/legacy', 'python', '2026-01-01')"
    )
    conn.execute("PRAGMA user_version = 5")
    conn.commit()
    conn.close()

    db = HarvesterStateDB(db_path)
    # P0-3 bumped the schema to v7 and the iter-2 audit (F3) to v8; a
    # pre-NEAR-2 DB migrates straight to the current version
    # (CREATE-IF-NOT-EXISTS migrations compose).
    assert db.conn.execute("PRAGMA user_version").fetchone()[0] == gh.SCHEMA_VERSION
    tables = {
        row[0]
        for row in db.conn.execute("SELECT name FROM sqlite_master WHERE type='table'")
    }
    assert "canonical_owner" in tables
    # legacy data intact
    assert db.lookup_content("deadbeef")["split"] == "train"
    db.close()


def test_lookup_claim_canonical_owner_roundtrip(tmp_path):
    """claim then lookup: the claimant's content sha is the owner."""
    db = HarvesterStateDB(str(tmp_path / "state.db"))
    assert db.lookup_canonical_owner("no-such-key") is None
    assert db.claim_canonical_owner("key-a", "sha-1") is True
    assert db.lookup_canonical_owner("key-a") == "sha-1"
    db.close()


def test_claim_canonical_owner_first_wins(tmp_path):
    """INSERT OR IGNORE first-wins: a later claimant returns False and
    never overwrites the original owner (mirrors claim_content)."""
    db = HarvesterStateDB(str(tmp_path / "state.db"))
    assert db.claim_canonical_owner("key-a", "sha-1") is True
    assert db.claim_canonical_owner("key-a", "sha-2") is False
    assert db.lookup_canonical_owner("key-a") == "sha-1"
    db.close()


# ========================= 3. compaction unifies splits


def test_compaction_routes_variant_into_owner_split(tmp_path):
    """The load-bearing case: a record and its eval-holdout formatting
    variant (different exact shas, would straddle pre-NEAR-2) land in
    the SAME split — the owner's — after one compaction. No record is
    deleted: both survive, each with its own exact sha."""
    out = tmp_path / "python"
    _stage(out, "org/dup", "sha1", [_rec(CODE), _rec(CODE_VARIANT)])
    db = HarvesterStateDB(str(tmp_path / "state.db"))

    # counterfactual: the variant's exact sha WOULD be eval-holdout
    assert gh.is_eval_holdout({"full_code": CODE}, HOLDOUT_RATIO) is False
    assert gh.is_eval_holdout({"full_code": CODE_VARIANT}, HOLDOUT_RATIO) is True

    gh._compact_category(out, "python", db, HOLDOUT_RATIO)
    train, ev = _materialized(out)

    splits = set()
    for recs in (train, ev):
        for rec in recs:
            splits.add("train" if recs is train else "eval")
    assert len(train) + len(ev) == 2  # nothing deleted
    assert splits == {"train"}  # variant followed its train owner

    # the exact-content index stays per-exact-sha: only the owner's sha
    # carries the split claim; the variant's own sha was never claimed
    assert db.lookup_content(gh._content_sha256(CODE)) is not None
    assert db.lookup_content(gh._content_sha256(CODE_VARIANT)) is None
    db.close()


def test_compaction_keeps_unique_record_prechange_split(tmp_path):
    """A unique record whose exact content was already claimed keeps its
    claimed split even when its holdout bucket would pick otherwise."""
    out = tmp_path / "python"
    _stage(out, "org/dup", "sha1", [_rec(OTHER_VARIANT)])
    db = HarvesterStateDB(str(tmp_path / "state.db"))
    # pre-change claim: the variant's exact sha owns "train"
    db.claim_content(
        gh._content_sha256(OTHER_VARIANT), "train", "org/dup", "python"
    )
    gh._compact_category(out, "python", db, HOLDOUT_RATIO)
    train, ev = _materialized(out)
    assert len(train) == 1 and ev == []
    assert train[0]["full_code"] == OTHER_VARIANT
    # and it is the canonical owner of its own key (first-seen = itself)
    assert (
        db.lookup_canonical_owner(gh._canonical_content_key(OTHER_VARIANT))
        == gh._content_sha256(OTHER_VARIANT)
    )
    db.close()


def test_compaction_preserves_record_count(tmp_path):
    """No deletion, no merge: N staged unique-content records materialize
    as exactly N corpus records across train+eval."""
    out = tmp_path / "python"
    _stage(
        out,
        "org/dup",
        "sha1",
        [_rec(CODE), _rec(CODE_VARIANT), _rec(OTHER, "org/other")],
    )
    db = HarvesterStateDB(str(tmp_path / "state.db"))
    gh._compact_category(out, "python", db, HOLDOUT_RATIO)
    train, ev = _materialized(out)
    assert len(train) + len(ev) == 3
    assert sorted(r["full_code"] for r in train + ev) == sorted(
        [CODE, CODE_VARIANT, OTHER]
    )
    # every distinct canonical key got exactly one owner row
    for code in (CODE, OTHER):
        assert db.lookup_canonical_owner(gh._canonical_content_key(code)) is not None
    db.close()


def test_compaction_exact_content_dedup_untouched(tmp_path):
    """The exact-content guard is exactly as before: two staged records
    with the identical full_code still collapse to one (they are also
    the same canonical key, but the collapse is the exact-sha one)."""
    out = tmp_path / "python"
    _stage(out, "org/dup", "sha1", [_rec(CODE), _rec(CODE)])
    db = HarvesterStateDB(str(tmp_path / "state.db"))
    gh._compact_category(out, "python", db, HOLDOUT_RATIO)
    train, ev = _materialized(out)
    assert len(train) + len(ev) == 1
    assert (train + ev)[0]["full_code"] == CODE
    # the exact sha is also the canonical owner (identical content is its
    # own first-seen variant)
    assert (
        db.lookup_canonical_owner(gh._canonical_content_key(CODE))
        == gh._content_sha256(CODE)
    )
    db.close()


def test_compaction_idempotent(tmp_path):
    """Compacting twice changes nothing: identical train/eval content and
    a stable canonical_owner table (no duplicate owners, no reshuffle)."""
    out = tmp_path / "python"
    _stage(
        out,
        "org/dup",
        "sha1",
        [_rec(CODE), _rec(CODE_VARIANT), _rec(OTHER, "org/other")],
    )
    db = HarvesterStateDB(str(tmp_path / "state.db"))
    gh._compact_category(out, "python", db, HOLDOUT_RATIO)
    train1, ev1 = _materialized(out)
    owners1 = sorted(db.conn.execute("SELECT * FROM canonical_owner").fetchall())
    claims1 = sorted(db.conn.execute("SELECT * FROM content_index").fetchall())

    gh._compact_category(out, "python", db, HOLDOUT_RATIO)
    train2, ev2 = _materialized(out)
    owners2 = sorted(db.conn.execute("SELECT * FROM canonical_owner").fetchall())
    claims2 = sorted(db.conn.execute("SELECT * FROM content_index").fetchall())

    assert [r["full_code"] for r in train1] == [r["full_code"] for r in train2]
    assert [r["full_code"] for r in ev1] == [r["full_code"] for r in ev2]
    assert owners1 == owners2
    assert claims1 == claims2
    db.close()


# ========================= 4. end-to-end: zero cross-split pairs


def test_scar_state_migrated_v5_conflicting_claims(tmp_path):
    """The defect's actual precondition (migrated-v5 scar state): a DB
    where BOTH exact shas of one canonical key already hold OPPOSITE
    content_index claims (owner_sha -> train, variant_sha -> eval, the
    pre-NEAR-2 leak shape) and canonical_owner is still empty.

    Owner staged first: the group must follow the OWNER's claim (both
    materialize in train), the variant's stale eval claim must survive
    unconsulted, the record count must be preserved, and a second
    compaction must be byte-stable. Mirror half: with the variant staged
    FIRST (its staging FILE sorts first), the group follows the
    VARIANT's existing claim (eval) — pinning first-seen-in-staging-order
    precedence, not 'oldest claim'."""
    for owner_first in (True, False):
        out = tmp_path / ("owner_first" if owner_first else "variant_first")
        db = HarvesterStateDB(str(tmp_path / f"scar-{owner_first}.db"))

        o_sha = gh._content_sha256(CODE)
        v_sha = gh._content_sha256(CODE_VARIANT)
        assert gh._canonical_content_key(CODE) == gh._canonical_content_key(CODE_VARIANT)
        assert o_sha != v_sha
        # the scar: both exact shas pre-claimed with OPPOSITE splits
        db.claim_content(o_sha, "train", "org/owner", "python")
        db.claim_content(v_sha, "eval", "org/variant", "python")
        # and canonical_owner is empty (the migrated-v5 shape)
        assert db.lookup_canonical_owner(gh._canonical_content_key(CODE)) is None

        # staging order = sorted staging-FILENAME order, so the record
        # that must be first-seen goes under the alphabetically first id
        if owner_first:
            _stage(out, "org/a_owner", "sha1", [_rec(CODE, "org/a_owner")])
            _stage(out, "org/z_variant", "sha1", [_rec(CODE_VARIANT, "org/z_variant")])
        else:  # mirror: variant seen first in staging order
            _stage(out, "org/a_variant", "sha1", [_rec(CODE_VARIANT, "org/a_variant")])
            _stage(out, "org/z_owner", "sha1", [_rec(CODE, "org/z_owner")])

        gh._compact_category(out, "python", db, HOLDOUT_RATIO)
        train, ev = _materialized(out)
        expected = "train" if owner_first else "eval"
        assert len(train) + len(ev) == 2  # no record deleted
        group = {
            r["full_code"]: "train"
            for r in train
            if r["full_code"] in (CODE, CODE_VARIANT)
        }
        group.update(
            {r["full_code"]: "eval" for r in ev if r["full_code"] in (CODE, CODE_VARIANT)}
        )
        assert group == {CODE: expected, CODE_VARIANT: expected}
        # the stale claim survived, unconsulted and never rewritten
        assert db.lookup_content(v_sha)["split"] == "eval"
        assert db.lookup_content(o_sha)["split"] == "train"
        # ownership went to the first-seen record in staging order
        assert (
            db.lookup_canonical_owner(gh._canonical_content_key(CODE))
            == (o_sha if owner_first else v_sha)
        )

        # second compaction is byte-stable
        before = ((out / "train.jsonl").read_bytes(), (out / "eval.jsonl").read_bytes())
        gh._compact_category(out, "python", db, HOLDOUT_RATIO)
        after = ((out / "train.jsonl").read_bytes(), (out / "eval.jsonl").read_bytes())
        assert before == after
        db.close()


def test_crash_window_claim_without_content_index_converges(tmp_path):
    """Crash between claim_canonical_owner and the owner's claim_content:
    canonical_owner(K, O_sha) is committed but content_index has no
    O_sha claim. The variant V compacts first and must claim the OWNER's
    sha (never its own); adding O later and re-compacting converges to
    one shared split with the canonical_owner row unchanged."""
    out = tmp_path / "python"
    db = HarvesterStateDB(str(tmp_path / "state.db"))
    o_sha = gh._content_sha256(CODE)
    v_sha = gh._content_sha256(CODE_VARIANT)
    key = gh._canonical_content_key(CODE)

    # the crash-window seed: canonical claim without an exact-content claim
    assert db.claim_canonical_owner(key, o_sha) is True
    assert db.lookup_content(o_sha) is None

    _stage(out, "org/dup", "sha1", [_rec(CODE_VARIANT)])  # only V staged
    gh._compact_category(out, "python", db, HOLDOUT_RATIO)

    # the absent branch claimed the OWNER's sha, not the record's own;
    # the split came from the VARIANT's holdout bucket (eval at 0.25)
    assert db.lookup_content(o_sha) is not None
    assert db.lookup_content(v_sha) is None
    assert db.lookup_content(o_sha)["split"] == "eval"

    # now the owner itself arrives: convergence, ownership unchanged
    _stage(out, "org/other", "sha1", [_rec(CODE, "org/other")])
    gh._compact_category(out, "python", db, HOLDOUT_RATIO)
    train, ev = _materialized(out)
    assert len(train) + len(ev) == 2
    group = {r["full_code"]: "train" for r in train if r["full_code"] in (CODE, CODE_VARIANT)}
    group.update({r["full_code"]: "eval" for r in ev if r["full_code"] in (CODE, CODE_VARIANT)})
    assert len(set(group.values())) == 1  # O and V share one split
    # the canonical_owner row survived both compactions unchanged
    assert db.lookup_canonical_owner(key) == o_sha
    db.close()


def test_end_to_end_two_cross_split_pairs_unified(tmp_path):
    """A synthetic corpus with TWO cross-split near-duplicate pairs (the
    NEAR-1 leak shape: formatting variant in the opposite split) is left
    with ZERO cross-split pairs after one compaction: every same-
    canonical-key pair is same-split, and no record was deleted."""
    out = tmp_path / "python"
    _stage(
        out,
        "org/dup",
        "sha1",
        [
            _rec(CODE, "org/one"),  # owner pair 1 -> train bucket
            _rec(CODE_VARIANT, "org/two"),  # variant, eval bucket pre-fix
            _rec(OTHER, "org/three"),  # owner pair 2 -> train bucket
            _rec(OTHER_VARIANT, "org/four"),  # variant, eval bucket pre-fix
        ],
    )
    db = HarvesterStateDB(str(tmp_path / "state.db"))

    # pre-fix counterfactual: both pairs straddle train/eval exactly the
    # way the measured production pairs do
    gh._compact_category(out, "python", db, HOLDOUT_RATIO)
    train, ev = _materialized(out)

    assert len(train) + len(ev) == 4  # nothing deleted or merged

    # same-canonical-key pairs must be same-split (the direct check the
    # acceptance asks for — no import from qa_qc)
    def split_of(code: str) -> str:
        for name, recs in (("train", train), ("eval", ev)):
            for rec in recs:
                if rec["full_code"] == code:
                    return name
        raise AssertionError(f"record not materialized: {code!r}")

    cross = 0
    for owner, variant in ((CODE, CODE_VARIANT), (OTHER, OTHER_VARIANT)):
        assert gh._canonical_content_key(owner) == gh._canonical_content_key(variant)
        if split_of(owner) != split_of(variant):
            cross += 1
    assert cross == 0
    db.close()
