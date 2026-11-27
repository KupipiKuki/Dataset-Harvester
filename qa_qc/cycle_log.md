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
