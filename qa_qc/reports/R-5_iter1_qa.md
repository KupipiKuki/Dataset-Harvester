# QA/QC Report — R-5, iteration 1

- Task: `R-5 | P1 | Retry/backoff: attempts, next_eligible_at columns; exponential backoff; dead-letter after N; EMPTY_DATASET stable-until-sha-change; short error codes in status | H-1b, M-6`
- Acceptance criteria (verbatim): "Failing dataset attempted ≤ N times; status column ≤ 64 chars; unit test over `needs_harvest` × status matrix"
- Binding addenda (REMEDIATION_PLAN.md §3 R-5, read): [R-1] SCHEMA_INVALID in the matrix; [R-3] explicit documented interleaved-streak decision + pin; consolidate attempts double-encoding; [R-4] dup-aware status, adopt/drop the claim bool, consider batch transactions; [R-2] taxonomy doc-block refresh, dead-letter-never-purges pinned, operator recovery documented.
- Repo: `O:\Data\Programming\Github\Dataset Harvester`, HEAD `47a5e98`, tree DIRTY: `gemma_dataset_harvester.py` (+262/−64), `tests/test_remediation_r3.py` (+42/−15), `tests/test_remediation_r4.py` (+4/−2), `tests/test_remediation_r5.py` (new, 33 tests). Nothing committed; README-level repo root clean.
- Verifier: DeepSeek V4.1 Flash 1017 (independent; no source/test edits).

## Verdict summary

| # | Gate | Result |
|---|------|--------|
| 1 | `pytest tests -v` | **PASS** — 106 passed: harvester 3, r1 17, r2 22, r3 13, r4 18, r5 33 |
| 2 | byte-identity (`test_harvester.py`, `r1`, `r2`, probes) vs 47a5e98 | **PASS** — all empty diffs |
| 3 | `pyflakes gemma_dataset_harvester.py tests qa_qc` | **PASS** — 0 findings |
| 4 | Probes | **PASS** — P5×3 `[INFO]`, tally 3/13, confirmed set exactly {P2a,P2b,P3}, no INFO→CONFIRMED flips |
| 5 | Scope + deviation confinement | **PASS** — 4 expected files; r3 diff = docstring + exactly 3 tests; r4 diff = exactly 1 test |
| 6 | Deviation ratification (3×r3, 1×r4) | **RATIFIED** — old expectations contradicted R-5's charter; new ones pin the mandate; no weakening |
| 7 | SCHEMA_INVALID no-timer judgment call | **REAL CONFLICT, REASONABLE RESOLUTION** — what-if build proves a timer breaks 5 tests incl. a fenced r1 test; acceptance criteria still met → flag for auditor |
| 8 | Firsthand state-machine checks (a)–(k) | **PASS** — 41/41 checks |
| 9 | R-2/R-3/R-4 regression spots | **PASS** — all green |
| 10 | Doc-block accuracy | **PASS with 2 wording defects** (flags 1–2) |

**Overall: PASS.** All three acceptance criteria hold, all carried addenda are addressed, and the state-machine rewrite did not regress R-2/R-3/R-4. The SCHEMA_INVALID deviation is a genuine, verified spec conflict with a defensible resolution — flagged for the auditor, not a failure. Two documentation sentences overstate the truth and should be corrected (flags 1–2).

---

## 1. Commands run

```
> python -m pytest tests -q
106 passed in 9.38s
per file: test_harvester 3, r1 17, r2 22, r3 13, r4 18, r5 33   (=106)

> git diff 47a5e98 -- tests/test_harvester.py tests/test_remediation_r1.py tests/test_remediation_r2.py qa_qc/probe_findings.py
(empty)

> python -m pyflakes gemma_dataset_harvester.py tests qa_qc
pyflakes-exit=0

> python qa_qc/probe_findings.py
[INFO] P5 status 'GEMMA_ERROR'  ... needs_harvest=False
[INFO] P5 status 'LOAD_ERROR'   ... needs_harvest=False
[INFO] P5 status 'EMPTY_DATASET'... needs_harvest=False
[INFO] P1a/P1b/P1c/P4/P6/P7/P8   (retired — unchanged)
[BUG-CONFIRMED] P2a, P2b, P3
PROBES COMPLETE: 3/13 suspected defects confirmed.      (exit 1, expected)

> git status --porcelain
 M gemma_dataset_harvester.py
 M tests/test_remediation_r3.py
 M tests/test_remediation_r4.py
?? tests/test_remediation_r5.py
?? qa_qc/reports/...            (verifier artifacts)
```

No INFO → BUG-CONFIRMED flips; probe file byte-identical to 47a5e98.

## 2. Acceptance criteria

| Criterion | Verdict | Evidence |
|---|---|---|
| "Failing dataset attempted ≤ N times" | **PASS** | Controlled-clock math (`R-5_iter1_verify.py` (a)/(b)): delays 6h/12h/24h/24h, boundary exact (False 1s before expiry, True at expiry), 5th consecutive transient failure → `ERROR_EXHAUSTED`, terminal even after 30 simulated days. Harvest-level (c): a failing loader is invoked **exactly 5** times across 10 simulated runs (12 runs in practice: 4 eligible attempts + 6 post-terminal skips). Zero-yield family cap stays 3 ((f),(r4)). SCHEMA_INVALID: cap 3 with no timer ((f)). EMPTY_DATASET: version-stable, never attempted again on the same version ((d), 90 simulated days). |
| "status column ≤ 64 chars" | **PASS** | (h): `LOAD_ERROR` + 600-char exception → stored `'LOAD_ERROR'` (no raw text, `'E'*10 not in status`), detail `'E'*500` in `schema_json.error_detail`; unknown 200-char status stored at 64; unknown `CODE: detail` stored at 64. The 10-status matrix test re-asserts `len(stored) <= 64` for every status. Only `record_result` writes this column (grep: no stale `LOAD_ERROR:`/`GEMMA_ERROR:` writes remain). |
| "unit test over `needs_harvest` × status matrix" | **PASS** | `test_needs_harvest_matrix_all_statuses` paramterizes all **10** statuses (HARVESTED, HARVESTED_DUP_ONLY, REJECTED_BY_GEMMA, YIELD_EXHAUSTED, ERROR_EXHAUSTED, EMPTY_DATASET, GEMMA_ERROR, LOAD_ERROR, HARVESTED_EMPTY, SCHEMA_INVALID) × same-version expectation + asserts a version change re-enables every status; my own independent matrix confirms each line ((a)–(g)). SCHEMA_INVALID is present (carried R-1). |

## 3. Carried addenda

| Addendum | Verdict | Evidence |
|---|---|---|
| [R-1] SCHEMA_INVALID in the matrix | **PASS** | Matrix row `("SCHEMA_INVALID", True)` + `test_zero_yield_family_immediately_reeligible_no_timer`; my (f). |
| [R-3] explicit interleaved-streak decision + pin | **PASS** | ONE global streak documented in the taxonomy block ("the family of the LATEST recording picks the escalation target… per-status counters would leave total attempts unbounded") and pinned by `test_interleaved_error_and_zero_yield_share_one_streak`. Independently reproduced both directions: error×2 → zero-yield at 3 → `YIELD_EXHAUSTED`; zero-yield×2 → error at 3 → 24h backoff (not terminal). |
| [R-3] consolidate the write-only `attempts` double-encoding | **PASS** | `attempts` now drives the cap/delay arithmetic; gating is `status` + `next_eligible_at` (documented). No second counter remains. |
| [R-4] dup-aware status | **PASS** | `HARVESTED_DUP_ONLY`: all-dup dataset → terminal status, saved 0, attempts 0; repeated versions re-enter and stay DUP_ONLY (never `YIELD_EXHAUSTED`); mixed dup+quarantine → `HARVESTED_EMPTY`. |
| [R-4] adopt or drop the claim bool | **PASS (adopted)** | `new_presence_claims` counts `claim_category_occurrence(...) is True` and gates DUP_ONLY. |
| [R-4] "consider batch transactions" | **NOT ADDRESSED (advisory)** | `claim_category_occurrence` / `claim_content` still commit per row. It was a "consider", not a mandate → flag 5. |
| [R-2] taxonomy doc-block refresh | **PASS with 2 wording defects** | All 10 statuses and both families documented, families match the code constants exactly, recovery documented (and proven to work, §4k). Two overstatements flagged (1–2). |
| [R-2] dead-letters never purge staging (pinned) | **PASS** | `test_error_exhausted_dead_letter_never_purges_staging` / `…yield_exhausted…` pin decoy staging survival; my (k) additionally proves the last good staging + corpus survive an ERROR_EXHAUSTED, including after a skipped run. |
| [R-2] operator recovery documented | **PASS** | DELETE-row procedure documented in the taxonomy block and **verified working** (k): row deleted → `needs_harvest` True → same-sha harvest succeeds → corpus rebuilt from staging. |

## 4. Deviations — ratification

`git diff 47a5e98 -- tests/test_remediation_r4.py`: exactly one assertion (`HARVESTED_EMPTY` → `HARVESTED_DUP_ONLY`) plus its comment; the other 17 r4 tests untouched.
`git diff 47a5e98 -- tests/test_remediation_r3.py`: docstring fence note + exactly 3 tests; the rest of the file untouched.

| Deviation | Ruling | Why |
|---|---|---|
| r3 `test_error_statuses_retry_forever_with_unchanged_sha` → `…_backoff_with_unchanged_sha` | **RATIFIED** | The old test asserted the exact behaviour R-5 was chartered to remove ("hard fence: error statuses remain re-eligible every run"); it even names probe P5. New version is stronger: short code, attempts=1, `len<=64`, skip, version-change recovery. |
| r3 `test_error_statuses_never_escalate_to_terminal` → `…_escalate_to_error_exhausted_after_max_attempts` | **RATIFIED** | Directly contradicted by the mandated dead-letter; new test pins backoff at each of the first 4 attempts, `ERROR_EXHAUSTED` at 5, and version-change recovery. |
| r3 `test_needs_harvest_matrix_for_r3_statuses` (unlisted in my handoff) | **RATIFIED — forced** | It asserted `needs_harvest=True` on the same version for `EMPTY_DATASET`, `LOAD_ERROR: x`, `GEMMA_ERROR: x`, i.e. the old P5 semantics for all three probe statuses; R-5 mandates False for exactly those. The adapted version **grows** from 5 to 8 statuses, keeps the three terminal skips, and keeps the version-change sweep. Coder self-reported it; no hidden adaptation. |
| r4 `test_cross_dataset_exact_duplicate_skipped_and_counted` | **RATIFIED** | The carried R-4 addendum explicitly mandates a dup-aware status; the old line's own comment said "(re-eligible, capped per R-3)" — the interim expectation. The rest of the test (one physical copy, `duplicates_skipped==1`, ownership) is unchanged. |

No other assertions were weakened or removed in either file (verified hunk-by-hunk and by the suite staying green).

## 5. SCHEMA_INVALID judgment call (prominent)

The plan bullet literally lists SCHEMA_INVALID among the statuses to get exponential backoff. The coder instead gives it attempts-counting + the same 3-attempt cap as `HARVESTED_EMPTY`, **no timer**, with the rationale "a timer would break the fenced R-1/R-3 pins".

**Is the conflict real? Yes, proven, not an excuse.** `qa_qc/reports/R-5_iter1_whatif.py` builds a scratch copy of the module with a single added timer branch for SCHEMA_INVALID (plan-literal) and runs the fenced suites against it:

```
=== tests/test_remediation_r1.py (byte-identical fence): 1 failed, 16 passed
  FAILED test_harvest_records_schema_invalid_on_hallucinated_column   (asserts needs_harvest is True)
=== tests/test_remediation_r3.py: 4 failed, 9 passed
  FAILED test_hallucinated_target_col_not_harvested_and_reeligible
  FAILED test_missing_target_col_on_accepted_map_records_schema_invalid
  FAILED test_schema_invalid_and_harvested_empty_share_the_same_cap
  FAILED test_needs_harvest_matrix_for_r3_statuses
=== tests/test_remediation_r5.py: 2 failed, 31 passed
  FAILED test_needs_harvest_matrix_all_statuses[SCHEMA_INVALID-True]
  FAILED test_zero_yield_family_immediately_reeligible_no_timer[SCHEMA_INVALID]
```

A plan-literal timer therefore requires editing the **fenced, byte-identical** `test_remediation_r1.py` plus two r3 tests the coder was not licensed to touch. Ruling: **documented, reasonable resolution → flag for auditor** (recommendation: amend the R-5 brief to say SCHEMA_INVALID is count-capped without a timer, and record the rationale in the audit report), not a failure. Acceptance impact: none — attempts are still bounded (3), status bounded, matrix covers SCHEMA_INVALID; and SCHEMA_INVALID is deterministic given (version, LLM reply), so a delay buys nothing while the cap does the bounding.

## 6. Firsthand verification — `qa_qc/reports/R-5_iter1_verify.py` (41/41 PASS)

Controlled clock (`gh.datetime` replaced with a fake returning a settable UTC instant):

```
[PASS] (a) attempt 1 arms 6h; skip inside the window
[PASS] (a) boundary: False 1s before expiry, True exactly at expiry
[PASS] (a) attempt 2 -> 12h; attempt 3 -> 24h; attempt 4 caps at 24h (cap binds before dead-letter)
[PASS] (b) 5th transient failure -> ERROR_EXHAUSTED (attempts=5, next=NULL), terminal after 30 days
[PASS] (b) version change re-enables; a success resets the streak
[PASS] (c) failing loader invoked exactly 5 times over 10 simulated runs
[PASS] (d) EMPTY_DATASET: no timer, streak increments, never time-eligible, version change re-enables + resets streak
[PASS] (e) error x2 then zero-yield at 3 -> YIELD_EXHAUSTED (stricter cap wins)
[PASS] (e) zero-yield x2 then error at 3 -> 24h backoff, not terminal
[PASS] (f) SCHEMA_INVALID: immediate re-eligibility, cap 3 -> YIELD_EXHAUSTED, no timer
[PASS] (h) 600-char detail -> status 'LOAD_ERROR' (<=64), detail <=500; unknown 200-char + 'CODE: detail' both <=64
[PASS] (i) corrupt timer fails open once then re-arms; NULL eligible; naive timestamp treated as UTC
[PASS] (k) ERROR_EXHAUSTED leaves last-good staging + corpus intact (decoy untouched, skipped run never purges)
[PASS] (k) documented DELETE-row recovery works (eligible -> HARVESTED -> corpus rebuilt)
[PASS] (g) all-duplicate -> HARVESTED_DUP_ONLY (terminal, saved 0, attempts 0); repeated versions never escalate; mixed -> HARVESTED_EMPTY
[PASS] (j) v2 -> v3 (version, column, data intact); legacy suffixed row retried once then normalized+backed off; backfill gated at v3
[PASS] (j) pre-R-3 -> v3 chains both migrations, data intact
[PASS] (d0) doc-block names all 10 statuses; families equal the code constants
[PASS] (r1) P7 zero-stale re-harvest end-to-end
[PASS] (r2) phantom presence repaired by compaction; content_index untouched
[PASS] (r3) quarantine stays one line across a sha change
[PASS] (r4) R-3 zero-yield cap still 3
[PASS] (r5) unchanged content on sha bump: HARVESTED, records_saved idempotent (2), one copy each
[PASS] (r6) ratio flip does not reshuffle claimed content
[PASS] (r7) presence cache matches the materialized corpus under the new statuses
FAILURES: 0
```

## 7. Flags (non-blocking, for the auditor)

1. **Doc-block claim is false for the zero-yield family.** The taxonomy block says: "a dead-lettered or exhausted dataset NEVER has its staging purged … **The corpus therefore always retains the last good version's records.**" True for `ERROR_EXHAUSTED` (verified (k): v1 staging + corpus survive), **false for `YIELD_EXHAUSTED` via a zero-yield version bump**: the completed row loop's purge deletes the old version's staging before the third attempt dead-letters, so the corpus goes empty — verified (k3): `v1 in corpus before=True, after YIELD_EXHAUSTED=False`. Behavior is the R-2 "version-bump-to-zero purges" policy (already flagged to the auditor in R-2 iter-1 and left unchanged). **Required doc fix:** scope the retention claim to the transient-error family and state the zero-yield purge consequence explicitly. Not acceptance-level; no behavior change prescribed.
2. **Upgrade comment overstates idempotency.** `:433` says the 2→3 re-run of the R-4 presence backfill "is a no-op" because of `INSERT OR IGNORE`. In fact the 2→3 upgrade re-inserts presence rows for every `content_index` entry that has no corpus backing (phantom re-creation): verified (j) `phantom after open=True`, removed by the first compaction (`False`). Harmless (compaction runs before any presence read in every category), but the comment should say "gated to one run per schema bump; phantoms it re-creates are repaired by the next compaction".
3. **`records_saved` on failure recordings.** A failed re-harvest overwrites the column with 0 although the corpus still holds the previous version's records (verified (k): `records_saved=0` with v1 present). Pre-existing (not introduced by R-5) but directly relevant to R-9's observability/manifest work; document or fix there.
4. **`HARVESTED_DUP_ONLY` is terminal and second-order.** If the owning dataset later re-harvests a version that drops the shared content, the dup-only dataset will not re-stage it (terminal until its own version changes), so the content can vanish from the corpus. Same class as the carried `YIELD_EXHAUSTED` dead-letter question (R-5/R-9), not new to this task.
5. **Batch transactions not implemented** (carried R-4 "consider"): `claim_content` / `claim_category_occurrence` still commit per row. Advisory only.
6. **`summary["datasets_harvested"]` does not count `HARVESTED_DUP_ONLY`** (verified (g): harvested=0, status DUP_ONLY). Defensible (no new rows) but R-9's counters should take an explicit position.
7. **SCHEMA_INVALID no-timer deviation** (§5): rule/record it in the brief + audit report; code rationale is already in the taxonomy block.

## Regression notes

- The state-DB rewrite left every R-2/R-3/R-4 invariant I previously verified intact (P7, phantom repair, quarantine idempotency, zero-yield cap, records_saved idempotency, ratio stability, presence rebuild), and `test_remediation_r2.py` / `test_harvester.py` / `test_remediation_r1.py` are byte-identical to HEAD.
- Probe tally improved exactly as specified (6/13 → 3/13) with no flips.
- Migration story verified both directions of the gate: schema 2→3 adds the column without touching data; pre-R-3 chains `attempts` + `next_eligible_at`; the R-2 presence backfill stays one-shot after version 3.

## QA artifacts

- `qa_qc/reports/R-5_iter1_verify.py` — 41 independent checks (all PASS, exit 0)
- `qa_qc/reports/R-5_iter1_whatif.py` — plan-literal SCHEMA_INVALID timer experiment (5 fenced-test failures; scratch copy removed)

VERDICT: PASS