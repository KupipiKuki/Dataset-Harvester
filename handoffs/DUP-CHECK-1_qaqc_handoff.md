# QAQC Handoff — `DUP-CHECK-1` (iteration 1)

> **Execution mode:** A (repo access)
> **Issued:** December 4, 2026 by the architect (session)
> **Repo:** `O:\Data\Programming\Github\Dataset Harvester`
> **Base commit (dispatch):** `1d52093`
> **Recorded handoff base:** `98d807e` (docs-only delta)
> **Working tree at issue:** DIRTY — expected change set: `gemma_dataset_harvester.py`,
> `tests/test_duplicate_report.py` (new), the two version pins, and the coder
> report/probe under `qa_qc/reports/`

---

## 1. Your role

You are **QAQC**: independent verifier, deliberately a different model family from the
coder. Do not modify source, tests, probes, or config; write evidence scripts and your
report only under `qa_qc/reports/`. When in doubt, FAIL with specifics.

**Provider substitution (record in your header):** the configured `mistral` integration
rejects its key (`Invalid API Key`), so this execution uses `opencode/glm-5.3-flash` —
the same GLM-5.3-Flash family as the intended `mistral/zai-glm-5-3-flash`. Independence
from the coder (Qwen) is intact; the intended roster stays in the agent frontmatter.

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

**Binding context:** reuse the export gate's `_scan_gate_view` / `_read_jsonl_strict`
read model; `_atomic_write_json` is the atomic writer; `qa_qc/near_dup_measure.py` is the
MinHash/LSH reference (64 hashes, 16 bands × 4 rows, 4-token shingles, blake2b, bucket
cap 60); `HARVESTER_VERSION` bumped to `0.9.0-live11` with the two literal pins; schema
stays v9.

## 3. Coder report (read in full)

`qa_qc/reports/DUP-CHECK-1_iter1_coder.md` — verdict **DONE**. Claims: 695-line audit
section; 28 tests; release-gate split 795/1; pyflakes 0; help lists both flags;
falsification 27/28 at `98d807e`; near is a MinHash estimate with honest candidate/bucket
caps; new tests include repeat/PYTHONHASHSEED determinism and read-only byte proofs.

## 4. Architect verification (reproduce, do not trust)

`qa_qc/reports/DUP-CHECK-1_iter1_orchestrator_verify.md`. Observed this session:
full suite **796 passed / 1 skipped**, release-gate split **795/1/1 deselected**, new
tests **28 passed**, pyflakes 0, help 0, fixture probe `PROBE-OK`; falsification at
`98d807e` **27 failed / 1 passed** (the pass is the generic argparse-invalid-float test;
the feature tests fail for the right reason); scope 3+3; version pins only; probe diff 0;
CR=0 on all six files.

## 5. Mandatory battery

```powershell
python -m pytest tests/ -q
python -m pytest tests -q -m "not parallel_speed"
python -m pytest tests/test_remediation_r14.py::test_full_seven_category_run_parallel_speedup -q
python -m pytest tests/test_duplicate_report.py -v
python -m pyflakes gemma_dataset_harvester.py
python gemma_dataset_harvester.py --help
python qa_qc/reports/DUP-CHECK-1_fixture_probe.py
git status --porcelain
git diff HEAD --stat
```

The `r14 parallel_speed` test is a known machine-load flake (it failed on the unmodified
baseline in the prior task); judge per sample, not one wall-clock run.

## 6. Firsthand requirements (do not trust the coder or the architect)

1. **Read model** — read `build_duplicate_report` and confirm it uses `_scan_gate_view`;
   absent view = 0, empty view = 0, skipped lines counted per reason, no state DB open,
   no network/LLM.
2. **Exact classes** — build a fixture with a full-record twin, a same-`full_code`
   different-header pair, a same-header different-code pair, and a near pair above and
   below the threshold; verify the counts, groups, `rows_with_duplicates`, and the
   four pair-split buckets by hand.
3. **Per-source** — verify `internal`/`cross_source` are pair counts, `rows_with_duplicates`
   and `unique_rows` are row counts, and the definitions match the report's own
   documentation; flag any place the naming could mislead.
4. **Near honesty** — confirm the MinHash parameters, the coordinate-agreement estimate,
   the candidate cap, bucket-cap skips, and `candidates_truncated` are recorded; confirm
   `near` is documented as a lower bound and exact/target/header are exact.
5. **Determinism** — run twice and with a different `PYTHONHASHSEED`; confirm
   byte-identical JSON and no wall-clock fields.
6. **Scope/absent/empty** — `--category` scoping, unknown category before work, all views
   absent, empty readable views, unparseable/non-object lines.
7. **Read-only** — digest every file in a fixture output tree (views, staging,
   quarantine, revised) plus a real state DB before/after; only
   `duplicate_report.json` may appear; the state DB must be byte-identical.
8. **Lock** — held lock -> `RUN_EXIT_LOCKED`, no report written; success releases its own
   lock; lock mode is `duplicate-report`.
9. **Composition** — `--revise + --duplicate-report` runs the audit and writes no
   manifest; document the `--export-check` precedence if you test it.
10. **Falsification** — worktree at `98d807e` + only the new test file; confirm the
    feature tests fail for the right reason. Identify the one passing test and rule on
    whether it is a vacuous guard.
11. **Pins/version** — the two pin diffs are literal-only; no test weakened; the probe
    file is untouched.

## 7. Judgment items (not automatic failures)

- `exact_record` includes `sha`/`harvested_at`; cross-revision copies may only appear as
  target/near. Is the semantic documented and useful?
- Missing/non-string `full_code` groups as `""` in `target`; degenerate-input rule.
- `internal`/`cross_source` are pair counts while `unique_rows` is a row count — is the
  report clear enough for an operator?
- Near is a lower bound (bucket cap / LSH recall); is the honesty block sufficient?
- `totals.categories` includes configured zero-row categories.
- Composition precedence (`--revise` runs audit; `--export-check` wins over audit).
- Performance at 31,647 rows (probe: 1,200 rows / 13.3s).

## 8. Verdict rules

FAIL if a battery item fails (allowing the documented r14 flake only when the isolated
speed check and the rest of the suite are green), an acceptance criterion is unmet, a
test is weakened/vacuous, scope drifts, EOL is broken, the audit mutates anything, or a
canonical sentence is false. PASS only when all of the above are clean.

## 9. Return contract

Write `qa_qc/reports/DUP-CHECK-1_iter1_qa.md` using the section order in
`handoffs/README.md` §7.6, and end both the file and your chat reply with the identical
`=== HANDOFF RETURN ===` block (ROLE: QAQC; verdict PASS/FAIL). FAIL requires numbered
FAILURES with evidence and an acceptance-testable required change; include the r14
samples and the release-gate split; record the provider substitution in the header.