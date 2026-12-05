# Coder Handoff — `DUP-CHECK-1` (iteration 1)

> **Execution mode:** A (repo access)
> **Issued:** December 4, 2026 by the architect (session)
> **Repo:** `O:\Data\Programming\Github\Dataset Harvester`
> **Base commit (HEAD):** `98d807e` on `main`
> **Working tree at issue:** clean

---

## 1. Your role

You are the **CODER**. Implement exactly **one** task and its regression tests. Do not
verify your own work; an independent QAQC pass follows.

Rules:

- Read the task and the binding context before editing.
- Scope discipline: only the read-only audit and its tests. No workflow/config changes.
- Do not weaken, delete, or skip existing tests or probe assertions.
- No new dependencies (stdlib only).
- UTF-8 / LF only (CR = 0) on every new/modified text file.
- Do not commit; leave the tree dirty for verification.

## 2. Objective

Add a **read-only duplicate audit** to the harvester so the promotion review can
measure duplicate content across the materialized corpus and, specifically, across
sources — including the five currently unverified/blocked sources. It must never
mutate the corpus, state DB, staging, or quarantine.

**Command:**

```
python gemma_dataset_harvester.py --config <cfg> [--category <cat>] --duplicate-report [--duplicate-threshold 0.9]
```

**Acceptance criteria:**

1. `--duplicate-report` scans the materialized `<output_dir>/<category>/{train,eval}.jsonl`
   views for the scoped categories (default: all), writes
   `<output_dir>/duplicate_report.json` atomically (sibling `.tmp` + fsync +
   `os.replace`), logs a one-line summary, and exits 0. It exits
   `RUN_EXIT_LOCKED` (2) if another run holds the run lock (own lock mode
   `duplicate-report`), and it does not harvest, call the network/LLM, or open/write
   the state DB.
2. The report measures four duplicate classes, each with exact counts and bounded
   examples:
   - **exact_record** — identical full record objects (canonical sorted-key JSON of the
     row as stored);
   - **target** — identical `full_code` strings;
   - **header** — identical `header` strings;
   - **near** — MinHash/LSH Jaccard similarity over `full_code` token shingles at the
     configured threshold (default 0.9; deterministic hashing; reference
     `qa_qc/near_dup_measure.py`). Near-dup is an estimate: record candidate-pair and
     bucket-cap counts honestly; exact/target/header are exact.
3. The report is **per category and per source**, with these minimum fields:
   - per category: `rows`, `train`, `eval`, and for each class `groups`, `pairs`,
     `rows_with_duplicates`, and the pair split by
     `same_source_same_split` / `same_source_cross_split` /
     `cross_source_same_split` / `cross_source_cross_split`;
   - per source (`dataset_id`): `rows`, `train`, `eval`, per-class
     `rows_with_duplicates` plus `internal` and `cross_source` counts, and
     `unique_rows` (no exact/target/header/near duplicate anywhere in scope);
   - a top-level `totals` and a `cross_category` block for pairs whose two rows are in
     different categories (when all categories are scanned).
4. The report is deterministic: two runs over the same inputs produce byte-identical
   JSON (no wall-clock fields; stable ordering; stable hashes). It records the
   threshold, the harvester version, and a `scan` block (rows, sources, candidate cap /
   bucket skips / truncation flags). Example lists are capped (e.g. 10 per class) and
   counts remain exact.
5. Missing/empty views are handled without crashing: absent view = 0 rows; an empty
   readable view = 0 rows. Unparseable/non-object lines are skipped and counted in the
   scan block (never silently treated as records).
6. `--category` scopes the scan to one category; the report records the scope and
   reports cross-category counts as 0/N/A for a scoped run.
7. `--help` documents `--duplicate-report` and `--duplicate-threshold`; the flag exits
   after writing the report and composes with nothing else (like `--export-check`).
8. The audit is read-only: assert in tests that all view bytes, the state DB bytes (if
   present), staging, and quarantine are unchanged after a run.

## 3. Binding context

- The export gate's strict scanner `_scan_gate_view` (`gemma_dataset_harvester.py:7502`)
  and `_read_jsonl_strict` (`:4174`) show the repository's newline-exact / JSON
  discipline. Reuse the same read model; do not duplicate a different parser.
- `_atomic_write_json` (`:3452`) is the atomic JSON writer; the report must use it or
  the identical discipline.
- `qa_qc/near_dup_measure.py` is the reference MinHash/LSH implementation (64 hashes,
  16 bands × 4 rows, 4-token shingles, blake2b minhash, bucket cap 60). It is
  standalone by design; adapt it into the module (stdlib only) rather than importing
  `qa_qc`.
- The promotion review already measured, on the pre-retirement candidate:
  0 identical-record overlaps, 0 `full_code` target overlaps, 70 train/eval
  `header` collisions (physics 3, chemistry 6, biology 11, electrical 8, python 42).
  Your audit is broader (within source, across sources, across categories) and must
  reproduce the same exact/target/header semantics on a fixture.
- Current candidate (read-only reference, do not touch): 31,647 rows after the 9-source
  retirement; the five unverified sources hold 2,310 rows. The architect will run your
  audit there after QAQC/audit.
- `HARVESTER_VERSION` is `"0.9.0-live10"`; this task changes observable CLI behavior,
  so bump it to `"0.9.0-live11"` and update the two literal pins
  (`tests/test_remediation_r6.py`, `tests/test_remediation_r16.py`) deliberately.
  Schema stays v9 (no DB change).

## 4. Current state

- Expected files: `gemma_dataset_harvester.py`, `tests/test_duplicate_report.py`
  (new), the two version pins. No `qa_qc/` tooling changes; no config changes.
- The production tree `harvested_datasets/`, `harvester_state.db`, the ops candidate,
  and `SNAP-20261203-PROD-BASE` are fenced — never write them.
- No probe maps to this task; `qa_qc/probe_findings.py` must remain byte-identical.

## 5. Mandatory battery

Run and report verbatim (exit codes + key lines):

```powershell
python -m pytest tests/ -q
python -m pyflakes gemma_dataset_harvester.py
python gemma_dataset_harvester.py --help
python -m pytest tests/test_duplicate_report.py -v
```

Expected: pytest fully green (769 collected + new), pyflakes exit 0, help shows
`--duplicate-report` / `--duplicate-threshold`, new tests green. Note: the
`r14 parallel_speed` wall-clock test is a known machine-load flake; report its
samples honestly, and use `-m "not parallel_speed"` plus the isolated test for the
governing distinction.

**New tests must cover (minimum):**

- exact-record, target, header and near-dup classification on a fixture with known
  pairs, including a near pair above and below the threshold;
- pair-bucket classification: same source/same split, same source/cross split,
  cross source/same split, cross source/cross split, and cross category;
- per-source `rows_with_duplicates`, `internal`, `cross_source`, and `unique_rows`;
- deterministic byte-identical report on repeat runs;
- `--category` scoping and absent/empty views;
- unparseable-line skip + scan count;
- read-only proof (views/state DB/staging/quarantine unchanged);
- lock refusal (RUN_EXIT_LOCKED, no report written);
- help surface / pre-fix regression proof (the flag does not exist pre-fix);
- bounded example lists while counts stay exact.

## 6. Firsthand requirements

- Reproduce the views→rows mapping yourself from `_scan_gate_view`; do not trust this
  handoff's line numbers.
- Build a small fixture output tree and verify each duplicate class by hand before
  relying on the report.
- Confirm the pre-fix binary lacks the flag (falsification): run the new test file
  against a `git worktree` at `98d807e` with only the new test file added; the
  help-surface/flag tests must fail there for the right reason. Use `git worktree`,
  never `git stash` on a dirty tree.
- Confirm the near-dup path finishes on a realistic fixture (>= 1,000 rows) without
  unbounded candidate growth; record the candidate/bucket-cap behavior.

## 7. Return contract

Write `qa_qc/reports/DUP-CHECK-1_iter1_coder.md` using the section order in
`handoffs/README.md` §7.6, and end both the file and your chat reply with the identical
`=== HANDOFF RETURN ===` block (ROLE: CODER; verdict `DONE` / `BLOCKED` /
`NEEDS-DECISION`; include FILES_CHANGED, TESTS_ADDED, APPROACH, PROBES, DEVIATIONS,
RISKS_FOR_AUDITOR, UNVERIFIED). Report observed values with command-output or
`file:line` evidence.

## 8. Fences

- Never write the checkout's `harvested_datasets/`, `harvester_state.db`, the ops
  candidate, or the snapshot.
- Do not change the export gate, its verdicts, or any policy/config.
- Do not weaken/delete/skip tests or probes; dependency additions are forbidden.
- One-off scripts go in `qa_qc/reports/`; task code goes in the module and its tests.
- UTF-8 / LF discipline; `ensure_ascii=False` stays with its newline-exact readers.
- **Mode B fallback** (chat-only coder): return full replacement files + exact commands;
  the orchestrator applies and only its runs count as evidence.