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
- The leak is a **near-duplicate** class. **Correction (2026-11-30, after
  NEAR-2):** the original wording generalised from three J=1.0 examples and
  implied all 69 were formatting variants. The measured decomposition is
  **9 same-canonical-key pairs (formatting/comment/whitespace) + 60
  token-differing pairs** — semantic near-dups such as `_zeros` vs `_ones`,
  different scraper targets, or a template pointed at another asset. At a
  stricter threshold the residual is **13 pairs at J >= 0.9** and **2 at
  J >= 0.95**.
- NEAR-2 (2026-11-30) closed the formatting class: canonical-content split
  ownership collapsed the 9 in-scope pairs to **0**, with no record loss. The
  60 token-differing pairs remain and require approximate MinHash/LSH ownership
  (scheduled as NEAR-3). A broader exact key over-merges 1,725 records
  (QAQC measurement), so it is not an acceptable substitute.
- Same-dataset pairs (67) are expected (instruction datasets repeat canonical
  examples); the cross-dataset, cross-split pairs are the concern.

## Recommendation (feeds D-4) — updated after the NEAR-2 measurement

Two mechanisms are needed, and the original single-task recommendation was
over-scoped:

1. **NEAR-2 — canonical (formatting) split ownership.** DONE 2026-11-30:
   token-based canonical key, first-owner-wins, schema v6, automatic backfill
   at compaction. Collapsed the 9 formatting pairs to 0; no record loss.
2. **NEAR-3 — approximate (MinHash/LSH) ownership.** NOT DONE, scheduled. The
   60 token-differing pairs (13 at J >= 0.9, 2 at J >= 0.95) need a
   similarity-threshold ownership rule: for each record, query an LSH index of
   already-owned corpus content; if Jaccard >= T, adopt the nearest owner's
   split, with a deterministic tie-break. Acceptance: cross-split pairs at the
   chosen threshold collapse to 0, unique records keep their split, no record
   deletion, and the split leak tests stay green. Choose T deliberately: 0.9
   targets 13 pairs; 0.95 targets 2; 0.8 targets 60 and risks over-merging.

Alternative (accept): keep exact + canonical ownership and document the
token-differing residual. Not recommended if the corpus is used for
evaluation-sensitive training.

## Caveats

- Signature Jaccard is an estimate; LSH can miss pairs whose bucket cap was hit.
  Treat 272/69 as a lower bound.
- The corpus changes as the production runs continue; re-measure after NEAR-2.
