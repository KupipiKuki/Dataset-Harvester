# Remediation Cycle Log

Status ledger for the coder→qaqc→auditor cycle (protocol: `.opencode/skills/remediation-cycle/SKILL.md`).
Newest entries at the bottom. Backlog of record: `AUDIT_REPORT.md` section 6.

<!-- Entries appended by the remediation lead. Format defined in the skill, Step 4. -->

## BASELINE — 2026-11-27 — PASS
- harness: verified end-to-end — `qaqc` agent (deepseek-v4.1-flash-1017#high) spawned, permission fence confirmed (source-edit denied; `qa_qc/reports/**` writable; auditor read-only); all 7 infrastructure files present; 3 distinct model families in roster.
- baseline state: pytest 3/3 green (stable on re-run) · pyflakes 0 findings · probes 13/13 BUG-CONFIRMED (expected pre-fix; no INFO lines, so no flip-regression possible yet).
- evidence: `qa_qc/reports/baseline_qa.md`
- observations carried forward: (1) `probe_findings.py` exits 0 only while all defects reproduce — R-16 CI must gate on per-probe lines, not exit code; (2) AUDIT_REPORT.md Appendix A footnote added (11 probe IDs = 13 assertions, P5 emits 3); (3) 3-test suite is thin — R-15 needed before "green" carries weight.
- suggested start order: R-1 → R-3 → R-4 (one PR block), then R-2 (layout change + migration check).

## R-1 — parse_schema_map validation choke point — DONE 2026-11-27
- iterations: 1 (qaqc fails: 0, auditor rejects: 0)
- files: `gemma_dataset_harvester.py` (SchemaMapError, strict/lenient coercion, parse_schema_map, _gemma_chat_completion refactor, repair re-prompt, literal-bool gate, SCHEMA_INVALID), `qa_qc/probe_findings.py` (P1b/P1c/P4 re-anchored with legacy fallback), `tests/test_remediation_r1.py` (new, 17 tests)
- probes retired: P1a, P1b, P1c, P4 (9/13 remain, owned by later tasks)
- evidence: `qa_qc/reports/R-1_iter1_qa.md`, `qa_qc/reports/R-1_iter1_checks.py`; QAQC PASS incl. worktree baseline cross-check (re-anchored probes 13/13-confirm on 0a9b8c6) + 4-way mutation test; auditor APPROVE (9 observations, 0 material)
- auditor suggestions carried forward:
  - craft: remove or comment `_strip_code_fences` (proven redundant vs `_extract_first_json_object`); do NOT add a third parsing helper layer in R-13.
  - R-13: consider making `preview_columns` a required positional param of `parse_schema_map` so cache rehydration can't silently skip existence validation; if kept optional, document None as test-only.
  - R-5: include `SCHEMA_INVALID` in the backoff-probe/status matrix (P5 today covers only GEMMA_ERROR/LOAD_ERROR/EMPTY_DATASET).
  - R-3: prefer defense in `harvest_category` (zero-yield guard and/or re-validation against preview keys) so the guarantee holds regardless of schema-map provenance.
  - R-15: pin two missing strict-path negatives as unit tests (numeric/garbage `is_raw_code_file`, non-string `header_col`).
  - R-9: `SCHEMA_INVALID` is invisible in summary counters — add a failure counter so schema failures surface in the manifest.

## R-3 — zero-yield guard + capped re-eligibility — DONE 2026-11-27
- iterations: 1 (qaqc fails: 0, auditor rejects: 0)
- files: `gemma_dataset_harvester.py` (+113/−5: pre-row-loop target_col re-validation → SCHEMA_INVALID, zero-yield guard at sole HARVESTED site → HARVESTED_EMPTY, `attempts` column + PRAGMA/ALTER migration, 3-strike YIELD_EXHAUSTED cap, status taxonomy doc-block), `tests/test_remediation_r3.py` (new, 13 tests)
- probes retired: P6 (8/13 remained at approval: P2a, P2b, P3, P5×3, P7, P8)
- evidence: `qa_qc/reports/R-3_iter1_qa.md` (+ `_verify.py`, `_observe.py`); QAQC PASS incl. falsification (all 13 tests fail against pre-fix module), P5 fence verified 15× alternating, legacy-DB migration built firsthand; auditor APPROVE (9 observations, 0 material) — R-1 auditor's "defense regardless of provenance" suggestion honored
- auditor suggestions carried forward:
  - R-5: decide zero-yield attempts counting vs interleaved error statuses (per-status counters vs global streak — make it explicit in R-5 acceptance); fold YIELD_EXHAUSTED/HARVESTED_EMPTY/SCHEMA_INVALID into the backoff probe/status matrix; extend attempts increment to error statuses; enforce M-6 ≤64-char status bound (LOAD_ERROR:/GEMMA_ERROR: still embed unbounded text); note `attempts` is currently write-only state (gating double-encoded in status) — consolidate or comment.
  - R-2/R-5: add acceptance for quarantine idempotency/dedup (content-hash or (dataset,sha) staging) so the bounded ≤3× duplication per version cannot silently recur.
  - R-9: explicit `schema_invalid`/`harvested_empty`/`yield_exhausted` summary counters (flagged by all three roles now).
  - R-16/R-5: document or CLI-ify YIELD_EXHAUSTED operator recovery (manual row removal).
  - cheap follow-up (R-5 or R-15): pin last_modified-only reset and interleaved-error streak reset as unit tests in the r3 file.
