# Baseline QA — harness validation & pre-remediation state

| | |
|---|---|
| **Date** | 2026-11-27 |
| **Role** | QAQC verifier (DeepSeek V4.1 Flash 1017 — different family from coder GLM-5.3) |
| **Task** | BASELINE RUN — no R-n executed yet; validate the QA harness and record pre-fix state |
| **Repo** | `O:\Data\Programming\Github\Dataset Harvester` (not a git repo — expected, see Notes N-3) |
| **Environment** | Windows win32, Python 3.14.6, pytest 9.2.0, pluggy 1.7.0, pyflakes available, pyyaml + huggingface_hub installed, `datasets` absent |
| **Verdict** | **PASS** — suite green (3/3), pyflakes clean, 13/13 probes BUG-CONFIRMED (correct baseline), cycle infrastructure present and internally consistent |

---

## 1. Test suite

Command: `python -m pytest tests -v`

```
platform win32 -- Python 3.14.6, pytest-9.2.0, pluggy-1.7.0
rootdir: O:\Data\Programming\Github\Dataset Harvester
plugins: anyio-4.15.1, Faker-40.43.0
collected 3 items

tests/test_harvester.py::test_discovery_deduplication_and_gated_filter PASSED [ 33%]
tests/test_harvester.py::test_python_ast_slicer                     PASSED [ 66%]
tests/test_harvester.py::test_end_to_end_harvest_quarantine_and_update_tracking PASSED [100%]

============================== 3 passed in 1.68s ==============================
```

Second run (`python -m pytest tests -q`) to test stability of the port-bound HTTP-server test:

```
...                                                                      [100%]
3 passed in 1.05s
```

Collection (`--collect-only`): 3 tests, no `skip`/`xfail` markers, no `tests/test_remediation_r*.py` present yet (expected at baseline). Result: **3 passed / 0 failed / 0 skipped** on both runs → not flaky in 2/2 runs.

## 2. Lint

Command: `python -m pyflakes gemma_dataset_harvester.py tests`

```
(no output)
EXITCODE=0
```

Result: **0 findings**.

## 3. Defect probes

Command: `python qa_qc/probe_findings.py`

```
[BUG-CONFIRMED] P1a is_raw_code_file='false' (string) is truthy -> AST-slice path -> silent record loss: bool schema yields 1 record(s); string 'false' schema yields 0
[BUG-CONFIRMED] P1b accept='false' (string) passes `if not schema_map.get('accept')` gate: bool('false')=True -> rejection ignored
[BUG-CONFIRMED] P1c header_col='null' (string) -> row.get('null') -> empty header record: header=''
[BUG-CONFIRMED] P2a decorated function sliced WITHOUT its decorator (semantics change): sliced code starts: 'def fib(n: int) -> int:'
[BUG-CONFIRMED] P2b async def functions are never harvested (only ast.FunctionDef checked): slice_python_functions(async src) == []
[BUG-CONFIRMED] P3 substring deprecation check quarantines VALID code that merely MENTIONS 'np.bool' in a docstring: fresh=False, reasons=['Deprecated API pattern: np.bool']
[BUG-CONFIRMED] P4 ask_gemma_schema_map has no ```json fence stripping; raw json.loads crashes on typical LLM output: Expecting value: line 1 column 1 (char 0)
[BUG-CONFIRMED] P5 status 'GEMMA_ERROR' with unchanged sha -> re-attempted every run (no backoff/cap): needs_harvest=True
[BUG-CONFIRMED] P5 status 'LOAD_ERROR' with unchanged sha -> re-attempted every run (no backoff/cap): needs_harvest=True
[BUG-CONFIRMED] P5 status 'EMPTY_DATASET' with unchanged sha -> re-attempted every run (no backoff/cap): needs_harvest=True
[BUG-CONFIRMED] P6 hallucinated column mapping -> HARVESTED with 0 records, then skipped forever: status/records=('HARVESTED', 0), needs_harvest_on_rerun=False
[BUG-CONFIRMED] P7 after SHA-change re-harvest, STALE v1 rows persist in output files (append-only, no versioning): total_records=2, stale_v1=1, records carry sha/version=False
[BUG-CONFIRMED] P8 identical full_code with different headers lands in BOTH splits (content-hash uses header+code): header 'variant 0' -> train, header 'variant 14' -> eval, same code

PROBES COMPLETE: 13/13 suspected defects confirmed.

EXITCODE=0
```

Per-probe tally (judged on lines, not exit code):

| Probe | Finding | State at baseline | Expected baseline |
|---|---|---|---|
| P1a | C-1 — string `is_raw_code_file` bypasses raw-code branch | BUG-CONFIRMED | ✅ confirmed |
| P1b | C-1 — string `accept:"false"` passes gate | BUG-CONFIRMED | ✅ confirmed |
| P1c | C-1 — `header_col:"null"` → empty headers | BUG-CONFIRMED | ✅ confirmed |
| P2a | M-1 — decorator dropped from slice | BUG-CONFIRMED | ✅ confirmed |
| P2b | M-1 — `async def` never harvested | BUG-CONFIRMED | ✅ confirmed |
| P3 | H-3 — substring freshness false-quarantine | BUG-CONFIRMED | ✅ confirmed |
| P4 | H-1a — no ```json fence stripping | BUG-CONFIRMED | ✅ confirmed |
| P5 (×3: GEMMA_ERROR / LOAD_ERROR / EMPTY_DATASET) | H-1b — infinite retry, no backoff | BUG-CONFIRMED ×3 | ✅ confirmed |
| P6 | C-3 — zero-yield `HARVESTED` skipped forever | BUG-CONFIRMED | ✅ confirmed |
| P7 | C-2 — stale v1 rows persist after re-harvest | BUG-CONFIRMED | ✅ confirmed |
| P8 | C-4 — same code in train **and** eval | BUG-CONFIRMED | ✅ confirmed |

**13/13 BUG-CONFIRMED — matches the expected pre-fix baseline.** No probe prints `INFO`; hence no flip-to-INFO regression baseline exists yet, and no "previously INFO → BUG-CONFIRMED" regression is possible at this stage.

Mapping check against `SKILL.md` §"Probe → task mapping" and `AUDIT_REPORT.md` Appendix A: P1a/P1b/P1c→R-1, P4→R-1, P6→R-3, P7→R-2, P8→R-4, P5→R-5, P3→R-7, P2a/P2b→R-10. Every probe emitted at baseline is covered by exactly one backlog task; no orphan probes, no task without a probe except R-6 (H-2, no probe by design — covered by acceptance criteria only), R-8/R-9/R-11…R-16 (criteria-only). Documented in the audit, so acceptable.

## 4. Cycle infrastructure

| Artifact | Path | Size | Status |
|---|---|---|---|
| Coder agent | `.opencode/agents/coder.md` | 2804 B | ✅ present; `mode: subagent`, model `glm-5.3#high`, edit allow / subagent deny |
| QAQC agent | `.opencode/agents/qaqc.md` | 3102 B | ✅ present; model `deepseek-v4.1-flash-1017#high`; edit `"*"` deny **then** `qa_qc/reports/**` allow (order correct for last-match-wins); subagent deny |
| Auditor agent | `.opencode/agents/auditor.md` | 3275 B | ✅ present; model `deepseek-v4-pro-0813#max`; edit deny all (read-only by design) |
| Remediation lead | `.opencode/agents/remediation-lead.md` | 2078 B | ✅ present; `mode: primary`; subagent allow only for coder/qaqc/auditor |
| Skill | `.opencode/skills/remediation-cycle/SKILL.md` | 6699 B | ✅ present; roster (3 distinct model families), preflight, probe→task map, 4-step protocol, iter cap = 3, Step-4 logging format, escalation, safety rails |
| Command | `.opencode/commands/remediate.md` | 191 B | ✅ present; frontmatter `agent: remediation-lead`, body `Run the remediation cycle for: $ARGUMENTS` |
| Cycle log | `qa_qc/cycle_log.md` | 302 B | ✅ present; header + "Entries appended by the remediation lead. Format defined in the skill, Step 4." — no entries yet (correct for baseline) |
| Probe script | `qa_qc/probe_findings.py` | 10192 B | ✅ present; offline, `sys.exit(0 if confirmed == len(RESULTS) else 1)` |
| Reports dir | `qa_qc/reports/` | — | ⚠️ did not exist at baseline; created by this report (see §5) — every agent's prompt/doc points at `qa_qc/reports/...`, so the directory is required infrastructure |

Cross-consistency checks performed:
- SKILL.md Step-2 prompt tells QAQC to write `qa_qc/reports/{ID}_iter{N}_qa.md`; the `qaqc` agent's permitted path is `qa_qc/reports/**` → consistent.
- SKILL.md probe-mapping paragraph states probe exit code is 0 only while all defects reproduce and "a nonzero exit code is the NORMAL state" after the first fix — this matches the observed script (`exit(0)` on 13/13) and my instruction to ignore the exit code.
- Iteration accounting (cap 3; QAQC FAIL and auditor REJECT each consume one) is stated identically in SKILL.md and `remediation-lead.md` → no contradiction.
- Step 4 bookkeeping (commit → cycle log entry → `✅ DONE {date}` prefix on the section-6 row only) matches the cycle-log header's "Backlog of record: AUDIT_REPORT.md section 6".

## 5. Write-permission design (qa_qc agent)

- Permitted: `qa_qc/reports/**` (edit allow). Empirically verified: this file was created at `qa_qc/reports/baseline_qa.md`, including creation of the missing `qa_qc/reports/` directory.
- Forbidden: every other path (`action: edit, resource: "*", effect: deny`), which includes `gemma_dataset_harvester.py`, `tests/**`, `qa_qc/probe_findings.py`, `AUDIT_REPORT.md`, `categories.yaml`, `.opencode/**`. No source edit was attempted, per instruction — this is a design/ordering review, not an empirical denial test.
- Rule ordering matters and is correct in `.opencode/agents/qaqc.md`: the deny-all rule precedes the allow-`qa_qc/reports/**` rule, so last-match-wins resolves reports to allow. (`auditor.md` has no corresponding allow rule → strictly read-only.)
- Shell is allowed for QAQC (`action: shell, resource: "*"`) — so the deny is an edit-tool guard, not a process sandbox. Any future escalation must rely on the prompt contract ("you NEVER modify source or test files") plus this frontmatter. Noted as a residual trust boundary, not a baseline defect.

## 6. Scope check

- Repo is not git-initialized (`Is directory a git repo: no`), so `git diff` is unavailable; scope was checked by full-tree inventory instead.
- Tree inventory at baseline: `.opencode/`, `qa_qc/`, `tests/`, `AUDIT_REPORT.md`, `categories.yaml`, `gemma_dataset_harvester.py`, `README.md`, `requirements.txt`, plus caches (`.pytest_cache/`, `__pycache__/`).
- No remediation artifacts exist: no `tests/test_remediation_r*.py`, no `qa_qc/reports/` (until this report), `qa_qc/cycle_log.md` has zero entries, no `✅ DONE` rows in `AUDIT_REPORT.md` section 6. Source tree is at its audited, un-remediated state.
- No files were modified by this QAQC run other than `qa_qc/reports/baseline_qa.md` (+ its parent directory).

## 7. Notes / observations (non-blocking)

- **N-1 Probe count wording.** The probe script prints 13 `[BUG-CONFIRMED]` lines but exposes **11 probe IDs** (P1a/P1b/P1c, P2a, P2b, P3, P4, P5, P6, P7, P8); Appendix A lists 11 rows while §1/§2 say "13/13". The numbers agree once you note P5 emits three checks (GEMMA_ERROR, LOAD_ERROR, EMPTY_DATASET). Recommend Appendix A note "P5 = 3 checks" so per-probe tallies in later QA reports can't be misread as a missing probe. Purely cosmetic — does not affect remediation accounting.
- **N-2 Probe exit-code inversion.** `probe_findings.py` exits **0** when all 13 defects reproduce and **1** when any is fixed. This is backwards from normal CI intuition but is documented in SKILL.md and in my instruction. Any future CI wiring must invert it or parse lines; flagged for R-16 (CI) so it is not wired as `probe_findings.py` = must-pass-zero.
- **N-3 Not a git repo.** Expected pre-cycle: SKILL.md preflight step 4 and `remediation-lead.md` both instruct `git init` + `.gitignore` + baseline commit at cycle start. Until then, scope checks must be inventory/`FILES CHANGED`-based (as done here). The first cycle run will make `git diff`-based scope checks available, which strengthens QAQC item 5 for every subsequent iteration.
- **N-4 Baseline test suite is thin (3 tests).** Green is necessary but weak evidence; R-15 is the task that widens it. No test weakening is possible yet because no remediation has occurred — this run establishes the "before" snapshot for the weakened-assertion check (specifically: `assert res2["datasets_skipped"] == 3` in the end-to-end test is the guard for R-2/R-5 work).
- **N-5 `datasets` not installed** in this environment (matches AUDIT_REPORT §7C). Probes and tests use injected loaders, so the baseline is reproducible offline; live-path verification remains out of scope until R-16.

---

## Verdict

All five baseline conditions hold:
1. `pytest tests -v` → 3 passed, 0 failed (stable across 2 runs).
2. `pyflakes gemma_dataset_harvester.py tests` → 0 findings.
3. `probe_findings.py` → 13/13 BUG-CONFIRMED = correct pre-fix baseline; probe→task mapping complete.
4. All seven cycle artifacts present, non-empty, mutually consistent (paths, model roster, iteration caps, log format).
5. `qa_qc/reports/` write capability verified by creating this file; source-edit permission is denied by design and correctly ordered.

**Baseline is coherent — remediation cycles may begin (suggested order per AUDIT_REPORT §6: R-1 → R-3 → R-4).**

`VERDICT: PASS`