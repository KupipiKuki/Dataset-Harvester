# Auditor Handoff — `DUP-CHECK-1` (iteration 1)

> **Execution mode:** A (repo access)
> **Issued:** December 4, 2026 by the architect (session)
> **Repo:** `O:\Data\Programming\Github\Dataset Harvester`
> **Base commit (dispatch):** `1d52093`
> **Recorded handoff base:** `98d807e` (docs-only delta)
> **Working tree at issue:** DIRTY — task change set only (list in §4). Workflow/handoff
> commits after `1d52093` are not part of the task; use `git status --porcelain` and
> `git diff HEAD --stat` for scope.

---

## 1. Your role

You are the **AUDITOR** — final judgment gate. QAQC has verified the battery and every
acceptance criterion mechanically. You have no write access to source/tests/probes/config;
you may write only `qa_qc/reports/DUP-CHECK-1_iter1_audit.md`. Read the code yourself and
judge.

**Provider substitution (record in your header):** the configured `mistral` integration
rejects its key (`Invalid API Key`), so this audit runs `opencode/mistral-large-4` — the
same Mistral Large 4 family as the intended `mistral/mistral-large-latest`. Independence
from coder (Qwen) and QAQC (GLM) is intact.

## 2. Objective and acceptance criteria (verbatim from the coder handoff)

**Objective:** add a read-only duplicate audit to the harvester so the promotion review
can measure duplicate content across the materialized corpus and, specifically, across
sources — including the five currently unverified/blocked sources. It must never mutate
the corpus, state DB, staging, or quarantine.

1. `--duplicate-report` scans the materialized `<output_dir>/<category>/{train,eval}.jsonl` views for the scoped categories (default: all), writes `<output_dir>/duplicate_report.json` atomically (sibling `.tmp` + fsync + `os.replace`), logs a one-line summary, and exits 0. It exits `RUN_EXIT_LOCKED` (2) if another run holds the run lock (own lock mode `duplicate-report`), and it does not harvest, call the network/LLM, or open/write the state DB.
2. The report measures four duplicate classes, each with exact counts and bounded examples:
   - **exact_record** — identical full record objects (canonical sorted-key JSON of the row as stored);
   - **target** — identical `full_code` strings;
   - **header** — identical `header` strings;
   - **near** — MinHash/LSH Jaccard similarity over `full_code` token shingles at the configured threshold (default 0.9; deterministic hashing; reference `qa_qc/near_dup_measure.py`). Near-dup is an estimate: record candidate-pair and bucket-cap counts honestly; exact/target/header are exact.
3. The report is per category and per source, with these minimum fields:
   - per category: `rows`, `train`, `eval`, and for each class `groups`, `pairs`, `rows_with_duplicates`, and the pair split by `same_source_same_split` / `same_source_cross_split` / `cross_source_same_split` / `cross_source_cross_split`;
   - per source (`dataset_id`): `rows`, `train`, `eval`, per-class `rows_with_duplicates` plus `internal` and `cross_source` counts, and `unique_rows` (no exact/target/header/near duplicate anywhere in scope);
   - a top-level `totals` and a `cross_category` block for pairs whose two rows are in different categories (when all categories are scanned).
4. The report is deterministic: two runs over the same inputs produce byte-identical JSON (no wall-clock fields; stable ordering; stable hashes). It records the threshold, the harvester version, and a `scan` block (rows, sources, candidate cap / bucket skips / truncation flags). Example lists are capped (e.g. 10 per class) and counts remain exact.
5. Missing/empty views are handled without crashing: absent view = 0 rows; an empty readable view = 0 rows. Unparseable/non-object lines are skipped and counted in the scan block (never silently treated as records).
6. `--category` scopes the scan to one category; the report records the scope and reports cross-category counts as 0/N/A for a scoped run.
7. `--help` documents `--duplicate-report` and `--duplicate-threshold`; the flag exits after writing the report and composes with nothing else (like `--export-check`).
8. The audit is read-only: assert in tests that all view bytes, the state DB bytes (if present), staging, and quarantine are unchanged after a run.

**Ruling context:** the promotion review is deciding the 5 blocked sources and the 70
train/eval question-header overlaps; this audit supplies the authoritative full
breakdown (within source, across sources, across categories, exact and near).

## 3. Evidence artifacts (read all)

- Coder report: `qa_qc/reports/DUP-CHECK-1_iter1_coder.md` (DONE).
- QAQC report: `qa_qc/reports/DUP-CHECK-1_iter1_qa.md` (PASS; independent fixture, 28/28 tests, falsification 27/28, determinism/read-only/lock/scoping/composition/threshold).
- QAQC evidence: `qa_qc/reports/DUP-CHECK-1_iter1_qa_probe.py`, `..._qa_calc.py`.
- Coder fixture probe: `qa_qc/reports/DUP-CHECK-1_fixture_probe.py`.
- Architect verification: `qa_qc/reports/DUP-CHECK-1_iter1_orchestrator_verify.md`.
- Binding handoff: `handoffs/DUP-CHECK-1_coder_handoff.md`; QAQC handoff: `handoffs/DUP-CHECK-1_qaqc_handoff.md`.

## 4. Changed files (task only)

```
 M gemma_dataset_harvester.py
 M tests/test_remediation_r16.py
 M tests/test_remediation_r6.py
?? tests/test_duplicate_report.py
?? qa_qc/reports/DUP-CHECK-1_fixture_probe.py
?? qa_qc/reports/DUP-CHECK-1_iter1_coder.md
?? qa_qc/reports/DUP-CHECK-1_iter1_orchestrator_verify.md
?? qa_qc/reports/DUP-CHECK-1_iter1_qa.md
?? qa_qc/reports/DUP-CHECK-1_iter1_qa_calc.py
?? qa_qc/reports/DUP-CHECK-1_iter1_qa_probe.py
```

Module +695/−3: audit section `:8278-8960`, two parser flags `:9080/:9094`, threshold
validation `:9196`, dispatch `:9318`, `HARVESTER_VERSION` live10→live11 `:818`. Two pins
are literal-only. Probe/config/staging/corpus untouched.

## 5. QAQC dispositions and flags

All seven judgment items ACCEPT: exact-record provenance scope; empty-`full_code`
grouping; pair-vs-row naming; near lower-bound honesty; zero-row categories; composition
precedence. Performance at 31,647 rows DEFERRED to the architect (fixture 1,200 rows /
13.3s; production run after audit).

Flags for you:
- The report JSON has no per-source pair/row **legend**; the definitions live in the
  docstring. QAQC calls it a cheap semantics fix for a future iteration, not a failure.
- `base`/`HI` estimate exactly 1.0 is a disclosed 64-hash signature collision (safe
  direction for triage: it over-includes, not under-includes).
- Stale `.git/worktrees` admin entries are a pre-existing box quirk.

## 6. Review dimensions (weigh in this order)

1. **Fit for the decision.** Does the report answer the promotion-review question —
   what is duplicated within a source, across sources (including the 5 unverified), and
   across categories — with semantics an operator can act on? Is anything material
   missing for the deferral/overlap rulings?
2. **Data-integrity/read-only.** `_scan_gate_view` as the sole read model; no state DB,
   network, LLM; atomic report; lock; only `duplicate_report.json` appears.
3. **Correctness of the counts.** Exact classes: equivalence groups, inclusion-exclusion
   pair splits, per-source pair-vs-row semantics, `unique_rows` across all classes.
   Near: MinHash/LSH construction, coordinate-agreement estimate, bucket/candidate caps,
   lower-bound honesty. Look for a class that can silently under- or over-count.
4. **Determinism and scale.** Byte-identical repeat runs, no wall-clock fields;
   candidate cap/bucket skips/truncation; 31k-row behavior and the risk of a truncated
   near result being read as complete.
5. **Operator usability.** Pair-vs-row naming without a legend; empty-`full_code`
   grouping; exact-record provenance scope; zero-row categories; composition precedence
   (`--revise` runs audit; `--export-check` wins).
6. **Test adequacy and falsification.** Do the 28 tests pin the invariants (not just the
   fixture)? Is the 27/28 pre-fix result sound? Is the single pre-fix pass vacuous? Is
   the version-pin change honest?
7. **Craft and truthfulness.** Do the docstrings/comments match behavior? Any false
   canonical sentence? Any scope creep or gate change?

## 7. Checks you may run (read-only)

```powershell
python -m pytest tests/test_duplicate_report.py -q
python -m pytest tests -q -m "not parallel_speed"
python -m pytest tests/test_remediation_r14.py::test_full_seven_category_run_parallel_speedup -q
python -m pyflakes gemma_dataset_harvester.py
python gemma_dataset_harvester.py --help
git status --porcelain
git diff HEAD --stat
```

The r14 `parallel_speed` test is a known machine-load flake (it failed on the unmodified
baseline earlier); judge per samples.

## 8. Verdict rules

REJECT only for material problems: a wrong/misleading count, a read-only or atomicity
breach, a determinism/scale defect that invalidates the report, missing negative coverage
for a fixed class, a false canonical sentence, or scope drift. Each REJECT needs numbered
REQUIRED-CHANGES. Do not reject for taste; record observations as SUGGESTIONS. APPROVE
means the task is done to audit standard and may be committed.

## 9. Return contract

Write `qa_qc/reports/DUP-CHECK-1_iter1_audit.md` (handoffs/README §7.6 order) and end both
it and your chat reply with the identical `=== HANDOFF RETURN ===` block (ROLE: AUDITOR;
verdict APPROVE/REJECT; REJECT requires numbered REQUIRED-CHANGES; findings tagged
`[material]`/`[observation]` with `file:line`; header records the provider substitution).