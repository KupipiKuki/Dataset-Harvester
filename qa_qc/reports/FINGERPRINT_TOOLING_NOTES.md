# Fingerprint / DB-freeze tooling notes — 2026-12-05

## 1. Why this note exists

The promotion review found that the refrozen fingerprint's DB hash matched a consistent
SQLite backup, not the live candidate file. The freeze was reconciled, but the tooling
lesson is recorded here so the next generation's fingerprint is reproducible and its
canonical bytes are unambiguous.

## 2. Logical table digest method

The refrozen fingerprint's `db.logical_digests` was produced as:

```
for each table T:
    rows = SELECT rowid, * FROM T ORDER BY rowid
           (fallback: SELECT * FROM T if no rowid)
    h = sha256( concat( json.dumps(row, default=str, sort_keys=True).encode("utf-8") for row in rows ) )
    record {rows: len(rows), sha256: h}
```

Tables covered: `harvested_datasets`, `license_decisions`, `split_role_decisions`,
`retired_sources`, `deferred_sources`, `content_index`, `content_category`,
`canonical_owner`, `schema_map_cache`, `harvest_meta`. Live and frozen DBs produced
identical row counts and digests for all ten.

## 3. Live file vs consistent backup

- Live candidate `harvester_state.db`: `7ca005c93dc7d0bfc4984343c0eac337ce1a446ddea86ad62a25fe65014bb0a0`.
- Frozen consistent backup `candidate/frozen_harvester_state_v10.db`:
  `a46f59971ee85f6a2f95b51684f730183b9c743d15653be51102c08e5f400f93` (matches the original
  fingerprint).
- A fresh `sqlite3.backup` reproduces the frozen hash exactly; the live file differs only
  in SQLite backup page/header layout. The gate replay against the frozen DB + checked
  output tree passes at exit 0.

**Rule for next time:** either (a) hash the live file directly and preserve the exact file,
or (b) hash a preserved consistent backup and record both the live-file hash and the
backup hash plus the digest method. Do not record a hash of a deleted temporary backup.

## 4. Repo vs candidate fingerprint copy

- Canonical approved artifact: `candidate/promotion_readiness_fingerprint_refrozen.json`
  (sha256 `6b3c169af09a311207e50b9b6f1ffa31a02e4bf1f7f1a8fcfd1aa570711e1b3d`).
- Repo mirror: `qa_qc/reports/PROMOTION_RULING_2026-12-05_refrozen_fingerprint.json` —
  **JSON-identical** but normalized to LF for the repo EOL gate, so its raw byte hash
  differs. Treat the candidate copy as canonical; the mirror is for review.
- Future tooling: normalize both copies or record both byte hashes explicitly.

## 5. Status

The 2026-12-05 promotion approval (auditor re-review `APPROVE_PROMOTION`) accepted the
reconciled freeze. This note is a non-blocking tooling carry for the next generation.