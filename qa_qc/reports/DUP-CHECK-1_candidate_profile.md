# DUP-CHECK-1 — candidate duplicate profile (31,647 rows)

## 1. Header

| Field | Value |
| --- | --- |
| Task | DUP-CHECK-1 candidate run (read-only duplicate audit) |
| Code state | `34b9de3` (DUP-CHECK-1 audited: QAQC PASS, auditor APPROVE, 0 required changes); tree clean at `85e3082` |
| Candidate | `O:\Data\Programming\Github\DatasetHarvester_Ops\PRODUCTION_REQUALIFICATION_2026-12-03\candidate\` |
| Config | `production_categories_candidate.yaml` (candidate-absolute output/state paths) |
| Input | 31,647 rows / 95 sources / 5 categories (after the 9-source retirement) |
| Command | `python gemma_dataset_harvester.py --config <candidate> --duplicate-report` |
| Exit / elapsed | **0** / **216.8 s** |
| Report | `candidate\duplicate_report_candidate.json` (134,713 bytes, sha256 `03a8b2b22e0e74c0e07617a6b360d79527a670a0bf4bac0825282f8331907a5b`) |
| Log | `candidate\duplicate_report_candidate.log` (753 bytes, sha256 `d0b464c1cd0ddfd6692bc25d71e26c3b159bcca1daab9d86c679c5d195635997`) |

## 2. Scan and class totals

Near-dup scan: 482,288 LSH buckets, **30,155 candidate pairs**, **1,731 verified pairs**
at 0.9, 20 buckets skipped over the 60-row cap, candidate cap 2M not reached
(`candidates_truncated: false`). Near is a MinHash/LSH **estimate** and a lower bound;
exact_record/target/header are exact.

| Class | Pairs | Rows with a duplicate | same src / same split | same src / cross split | cross src / same split | cross src / cross split |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| exact_record | **0** | 0 | 0 | 0 | 0 | 0 |
| target (`full_code`) | **37** | 50 | 0 | 0 | **37** | 0 |
| header | **68,402** | 1,208 | 56,748 | **11,338** | 242 | **74** |
| near (>= 0.9) | **1,731** | 758 | 1,028 | 286 | 385 | 32 |

Cross-category block: exact 0, **target 37**, header 0, near 37. The header class has
**no cross-category pairs**; the target/near cross-category pairs are the generic-answer
artifacts described in §4.

## 3. Per-category

| Category | Rows (train/eval) | Header pairs (rows) | Header cross-split pairs | Near pairs (rows) | Distinct train/eval header overlap |
| --- | --- | --- | ---: | --- | ---: |
| python | 15,422 (13,892 / 1,530) | 1,514 (466) | 377 | 123 (112) | 41 |
| physics | 4,200 (3,795 / 405) | 21 (26) | 5 | 34 (33) | 3 |
| chemistry | 4,788 (4,338 / 450) | 79 (86) | 12 | 319 (264) | 6 |
| biology | 3,745 (3,446 / 299) | 60 (102) | 13 | 10 (20) | 11 |
| electrical | 3,492 (3,172 / 320) | 66,728 (528) | 11,005 | 1,208 (279) | 8 |
| **total** | **31,647** | **68,402** | **11,412** | **1,731** | **69** |

## 4. Reconciling the pair counts with the operator's "70"

The operator report measured **70 identical header strings across train/eval**
(physics 3, chemistry 6, biology 11, electrical 8, python 42). The audit reproduces the
same metric on the post-retirement corpus: **69 distinct header values** (python 41,
physics 3, chemistry 6, biology 11, electrical 8). The one-value difference is a header
that disappeared with the 9-source retirement. **The "70" was a count of distinct header
values, not row pairs.**

The audit's **11,412 cross-split header pairs** are a different, much larger exposure
metric: one repeated header contributes `train_count × eval_count` pairs. Electrical is
the dominant case:

| Header (escaped) | train rows | eval rows | pairs |
| --- | ---: | ---: | ---: |
| `\u0412\u044b \u044f\u0432\u043b\u044f\u0435\u0442\u0435\u0441\u044c \u044d\u043b\u0435\u043a\u0442\u0440\u043e\u0438\u043d\u0436\u0435\u043d\u0435\u0440\u043e\u043c...` (Russian "You are an electrical engineer..." instruction) | 319 | 33 | **10,527** |
| a second Russian instruction variant ("You are an electrical engineer... design...") | 90 | 5 | **450** |
| further Russian variants | 16 / 8 | 1 / 1 | 16 / 8 |
| genuine one-off questions (DC motor, etc.) | 1 | 1 | a few |

This is a **repeated instruction/preamble in the `header` field**, not 10,527 distinct
question collisions. The field is the question side of the pair; the answer is
`full_code`. It is a data-quality / template-repeat issue, not answer leakage. A naive
"drop every eval row whose header appears in train" filter would remove ~33 electrical
eval rows (and fewer elsewhere), but should be a deliberate normalization task, not a
blind dedupe.

The **37 target pairs** are also generic-answer artifacts: the values are `"0"`, `"1"`,
`"2"`, `"3"`, `"4"`, `"8"`, `"A"`, `"C"` (three rows per value, across unrelated
categories), all **cross-source / same-split / cross-category**. `exact_record` is **0**
and the train/eval target overlap is **0**, so these are not record or answer leaks; they
are single-character answer strings that happen to match. They should not drive release
decisions.

## 5. The five blocked (unverified) sources

The audit's per-source blocks (all values are counts; `unique_rows` is the number of rows
with no duplicate of any class):

| Source | Category | Rows | Unique rows | Header rows (internal / cross pairs) | Near rows | Target rows |
| --- | --- | ---: | ---: | --- | ---: | ---: |
| `CodeT5SmallCAPS/CAPS_Python` | python | 500 | **499** | 0 — all 500 headers are the empty string | 1 | 0 |
| `code-rag-bench/github-repos-python` | python | 500 | **484** | 12 (16 / 138) | 4 | 0 |
| `dlface/python_code_starcoder_completion` | python | 500 | **494** | 5 (4 / 0) | 1 | 0 |
| `vlinhd11/python-github-code` | python | 500 | **476** | 24 (54 / 103) | 0 | 0 |
| `maximkayo/biology_default_guacomole` | biology | 310 | **310** | 0 | 0 | 0 |
| **total** | | **2,310** | **2,263** | | | |

Key facts for the deferral:

- The five sources are **2,263/2,310 unique rows**; they are not redundant copies of the
  retained corpus. Deferring them is a **preservation** decision, not a dedup cleanup.
- `CAPS_Python` has **500 empty headers**. Under the schema it is a code-only source with
  no question side — not a valid header→code QA pair as-is. Its 500 targets are unique.
- `maximkayo` is **100% unique** (310/310); deferral is the only way to keep it available
  for later verification.
- The small header overlaps (`code-rag-bench` 8 distinct shared, `vlinhd11` 7, `dlface`
  5) are shared boilerplate/questions, not targets; they do not make the sources
  redundant.

## 6. Implications

1. **Deferral is safe and lossless if archived:** 2,263 unique rows move to a preserved
   `deferred/` entry with a ledger and duplicate profile; the release views drop to
   **29,337 rows**. The five sources can be re-verified later from the archive.
2. **The 70 ruling is really a 69-distinct-header ruling plus a boilerplate exposure:**
   - Distinct question/header collisions: **69** (unchanged in kind from 70).
   - Pair exposure: **11,412**, 92% from one repeated Russian electrical instruction.
   - Recommendation: accept the 69 as-is for release; record the electrical boilerplate
     as a known template-repeat/data-quality item (and a future normalization task if
     the owner wants the pair exposure reduced). Do not treat the 37 generic-answer
     target pairs as leakage.
3. The audit took 217 s on 31,647 rows; repeat runs are deterministic (same report
   bytes) and read-only.

## 7. Evidence

- `duplicate_report_candidate.json` / `.log` (paths and sha256 in §1) — the authoritative
  machine-readable profile.
- `qa_qc/reports/DUP-CHECK-1_iter1_{coder,qa,audit}.md`,
  `..._orchestrator_verify.md`, `..._qa_probe.py`, `..._qa_calc.py`,
  `qa_qc/reports/DUP-CHECK-1_fixture_probe.py` — the audited tool and its evidence.
- Candidate views: 31,647 rows / 95 sources / 5 categories; 9 retired exclusions still
  recorded in `retired_sources`; 0 view failures at the post-retirement gate (exit 3,
  5 blocked).

```text
=== CANDIDATE AUDIT RETURN ===
TASK: DUP-CHECK-1 candidate run
CODE_COMMIT: 34b9de3
ROWS: 31647 (95 sources, 5 categories)
EXACT_RECORD: 0 pairs
TARGET: 37 pairs (all cross-source/same-split/cross-category; generic 1-char answers)
HEADER: 68402 pairs; 11412 cross-split; 69 distinct train/eval header values
NEAR (>=0.9): 1731 pairs (lower bound; 20 buckets over cap, not truncated)
FIVE_BLOCKED: 2310 rows, 2263 unique; CAPS 500 empty headers; maximkayo 310 unique
ELECTRICAL_BOILERPLATE: one Russian instruction 319 train x 33 eval = 10527 pairs
RUNTIME: 216.8 s; deterministic; read-only
REPORT: candidate\duplicate_report_candidate.json (sha256 03a8b2b2...)
VERDICT: MEASURED
=== END CANDIDATE AUDIT RETURN ===
```