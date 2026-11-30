# NEAR-1 — near-duplicate measurement of the production python corpus

Date: 2026-11-30. Task: `COMPLETION_SUBPLAN.md` §4 Wave 3 (D-4).
Scope: read-only measurement; no pipeline change.

## Method

- Corpus: `harvested_datasets/python/{train,eval}.jsonl` — **13,657 records**
  (after LIVE-3).
- Tokens: `[A-Za-z_]\w* | \d+ | [^\s\w]`; 4-token shingles; short texts use the
  whole normalized string as one shingle.
- MinHash: 64 permutations (blake2b, 8-byte digests); LSH 16 bands x 4 rows;
  candidate buckets capped at 60 members to bound pair expansion.
- Jaccard estimated on the 64 signatures; pairs reported at >= 0.9 and 0.8-0.9.
- 4,303 LSH candidate pairs inspected.

## Results

| Measure | Count |
|---|---|
| Records | 13,657 |
| Near-duplicate pairs (J >= 0.8) | **272** |
| — J >= 0.9 | **94** |
| — 0.8 <= J < 0.9 | **178** |
| Same-dataset pairs | 67 |
| **Cross-split pairs (train<->eval leak)** | **69** |

Representative cross-split pair (J = 1.0):

- train `ronantakizawa/python-code-instructions-japanese` vs eval
  `Arjun-G-Ravi/Python-codes` — `def factorial(n):` with trailing spaces versus
  the same code without them.
- train `jtatman/python-code-dataset-500k` vs eval `Arjun-G-Ravi/Python-codes` —
  the same `factorial` implementation at two indentation styles.

## Interpretation

- The exact-content guarantee (`sha256(full_code)`) is intact: those pairs are
  **different strings**, so they correctly received different content hashes.
- The leak is a **near-duplicate** class: whitespace, indentation and formatting
  variants of the same code can straddle the train/eval boundary. This is A-1
  residual 1 (MinHash deferred until a real corpus existed). The corpus now
  exists, and the measured rate is **69 cross-split pairs** — 0.5% of records at
  the conservative end, but a real, reproducible leak vector for a product whose
  core guarantee is leak-free splits.
- Same-dataset pairs (67) are expected (instruction datasets repeat canonical
  examples); the cross-dataset, cross-split pairs are the concern.

## Recommendation (feeds D-4)

Implement a **normalized-content dedup key** before split assignment — e.g.
whitespace/comment-normalized token stream, or MinHash/LSH with a
split-ownership rule — as a separate task (`NEAR-2`), with:

1. a normalization function (pure, tested) that maps formatting variants to one
   key without changing the stored `full_code`;
2. split ownership by the normalized key (the existing `content_index` schema
   stays; the key changes);
3. a migration note: existing split assignments are unaffected unless the
   corpus is re-materialized with the new key (a re-harvest or a one-off
   re-key pass);
4. acceptance: the 69 cross-split pairs collapse to 0 on the current corpus,
   exact-content dedup behavior is unchanged, and the split leak tests stay
   green.

Alternative (accept): document the 69-pair rate as a known quality residual and
keep exact-content dedup only. Not recommended if the corpus is used for
evaluation-sensitive training.

## Caveats

- Signature Jaccard is an estimate; LSH can miss pairs whose bucket cap was hit.
  Treat 272/69 as a lower bound.
- The corpus changes as the production runs continue; re-measure after NEAR-2.
