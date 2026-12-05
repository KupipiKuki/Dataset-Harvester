# DUP-CHECK-1 iteration 1 — auditor report

## 1. Header

| Field | Value |
| --- | --- |
| Task | DUP-CHECK-1 — read-only duplicate audit (`--duplicate-report` / `--duplicate-threshold`) |
| Role | AUDITOR (Mode A, repo access; write access limited to this report) |
| Handoff | `handoffs/DUP-CHECK-1_auditor_handoff.md` (binding) |
| Base commit | dispatch base `1d52093`; HEAD at audit `ab82c15` (docs-only handoff commits in between; task diff measured against HEAD/`1d52093` identically for tracked files) |
| Date | 2026-12-04 |
| Tree state | dirty, uncommitted, exactly the task change set: `M gemma_dataset_harvester.py`, `M tests/test_remediation_r6.py`, `M tests/test_remediation_r16.py`, `?? tests/test_duplicate_report.py`, `?? qa_qc/reports/DUP-CHECK-1_*` (fixture probe, coder report, orchestrator verify, qa report + 2 one-off scripts) |
| Provider substitution | the configured `mistral` integration rejects its key (`Invalid API Key`), so this audit ran `opencode/mistral-large-4` — the same Mistral Large 4 family as the intended `mistral/mistral-large-latest`. Independence from the coder (Qwen) and QAQC (GLM) is intact. |

## 2. Commands run + trimmed output

```text
> git status --porcelain
 M gemma_dataset_harvester.py
 M tests/test_remediation_r16.py
 M tests/test_remediation_r6.py
 ?? qa_qc/reports/DUP-CHECK-1_fixture_probe.py
 ?? qa_qc/reports/DUP-CHECK-1_iter1_coder.md
 ?? qa_qc/reports/DUP-CHECK-1_iter1_orchestrator_verify.md
 ?? qa_qc/reports/DUP-CHECK-1_iter1_qa.md
 ?? qa_qc/reports/DUP-CHECK-1_iter1_qa_calc.py
 ?? qa_qc/reports/DUP-CHECK-1_iter1_qa_probe.py
 ?? tests/test_duplicate_report.py

> git diff HEAD --stat
 gemma_dataset_harvester.py    | 695 +++++++++++++++++++++++++++++++++++++++++-
 tests/test_remediation_r16.py |   2 +-
 tests/test_remediation_r6.py  |   2 +-
 3 files changed, 696 insertions(+), 3 deletions(-)
 (git diff HEAD -- qa_qc/probe_findings.py qa_qc/near_dup_measure.py configs/ = empty;
  diff hunks in the module: @@ -807 (version comment), @@ -8274 (+664 audit section),
  @@ -9074 (parser flags), @@ -9193 (threshold validation), @@ -9312 (dispatch))

> python -m pytest tests/test_duplicate_report.py -q
 28 passed in 20.88s                                            DUP_EXIT=0

> python -m pytest tests -q -m "not parallel_speed"
 795 passed, 1 skipped, 1 deselected in 101.19s                NOSPEED_EXIT=0

> python -m pytest tests/test_remediation_r14.py::test_full_seven_category_run_parallel_speedup -q  (x3 isolated samples)
 1 failed in 27.17s / 27.40s / 28.74s — ratio assert (ratio < 3.0 under current box load)
   (coder/architect/QAQC samples: green in-suite and/or isolated 26.37-28.38s; the test
   also failed on the unmodified baseline in a prior task — known machine-load flake)

> python -m pyflakes gemma_dataset_harvester.py
 (no output)                                                   PYFLAKES_EXIT=0

> python gemma_dataset_harvester.py --help
 [--duplicate-report] [--duplicate-threshold DUPLICATE_THRESHOLD] + full help entries  HELP_EXIT=0

> python qa_qc/reports/DUP-CHECK-1_fixture_probe.py
 PROBE_EXIT=0 — hand-derived counts reproduced: scan rows 12, views 4/absent 2/empty 1,
 skips {MALFORMED_JSONL:1, NON_OBJECT_RECORD:1}; near @1.0 = 15, @0.9/0.7/0.5 = 21;
 sim matrix base/hi 1.0, base/mid 0.953125, base/lo 0.296875;
 BIG: rows=1200 elapsed=21.28s near=target=candidates=17581, skips 0, truncated False
```

## 3. Per-criterion table (auditor judgment over the 8 acceptance criteria + the 7 handoff review dimensions)

| # | Item | Verdict | Evidence |
| --- | --- | --- | --- |
| 1 | Atomic write, one-line summary, exit 0, RUN_EXIT_LOCKED(2) own mode, no harvest/network/LLM/state-DB | CONCUR MET | `_run_duplicate_report` `gemma_dataset_harvester.py:8893`: `_acquire_run_lock(lock_path, "duplicate-report")` (`:8908`, O_CREAT\|O_EXCL at `:7320`) → `RUN_EXIT_LOCKED` on refusal before any scan; `_atomic_write_json` (`:3457-3472`: sibling `.tmp` + flush + fsync + `os.replace`); one `LOG.info("Duplicate audit: ...")` (`:8920`); release in `finally`; dispatch `:9318` returns immediately. Tests: lock refusal rc==2/no report/holder untouched; lock-mode spy; atomic-writer spy; `test_state_db_is_never_opened` booby-traps `HarvesterStateDB` + `urlopen` |
| 2 | Four classes, exact counts + bounded examples; near = MinHash/LSH estimate with honest caps | CONCUR MET | exact_record keyed on `_canonical_record_json` (`:8359`), target on `full_code` (missing/non-string → `""`, documented), header on non-blank string; near construction at `:8353` verified line-by-line against `qa_qc/near_dup_measure.py` — identical token regex, `<5`-token fallback, shingle window, `blake2b(f"{k}|{shingle}", digest_size=8)` over 64 hashes, 16×4 banding, bucket cap 60; module additionally counts `buckets_skipped_over_cap` and caps candidates at 2M with `candidates_truncated` flag (`:8750`, `:8766-8775`). Coordinate-agreement estimate `:8382`. 1,200-row test proves the bucket cap bites (skips==3) and counts stay bounded |
| 3 | Per category + per source minimum fields, 4-bucket split, totals, cross_category | CONCUR MET | I re-derived the canonical fixture by hand from the code and got exactly the pinned numbers: target 10 pairs split {3,3,3,1}, header 4 {1,1,1,1}, near 21 {10,5,5,1}, exact 1 {1,0,0,0}; per-source src_a internal {1,6,1,15} / cross {0,4,2,6} / rwd {2,4,3,6} / unique 1; cross_category {0,4,0,6}. The inclusion-exclusion in `_dup_split_from_groups` (`:8412-8441`) is algebraically correct (ssss=both_same; sscs=same_source−both; csss=same_split−both; cscs=total−same_source−same_split+both). Per-source internal = C(n,2) within group, cross = n·(g−n) (`:8485-8491`) — exact. `unique_rows` = source rows in no pair of any class via `involved_any` union (`:8804-8822`) |
| 4 | Determinism: byte-identical repeats, no wall-clock, threshold + version + scan block, capped examples with exact counts | CONCUR MET | No `datetime` anywhere in the report path (verified by reading `:8667-8891` and by the needle-scan test); all iteration orders sorted/fixed (`dup_groups` sorted at `:8470`, `sorted(candidates)` `:8752`, `skipped_reasons` sorted, `sources` sorted, near examples sorted by (-sim,a,b)); blake2b content hashes only. `threshold` `:8849`, `harvester_version` `:8848`, `scan` `:8881-8889`. Tests: repeat byte-equality + `-X hash_seed` subprocess byte-equality + 1,200-row repeat determinism — all green in my run |
| 5 | Absent = 0 rows, empty readable = 0 rows, unparseable/non-object skipped + counted | CONCUR MET | `:8694-8725`: absent view → `absent_views+=1`, continue; `_scan_gate_view` (`:7507-7578`) reused as the SOLE read model (no second parser); file-level failures (`line=None`, VIEW_MISSING/UNDECODABLE/UNREADABLE) excluded from line skips, line-level skips itemized per reason. Tests pin scan {rows 12, views_read 5, absent 1, empty 2, skips 2} and the all-absent zero report with no DB file created |
| 6 | `--category` scoping; scope recorded; cross-category 0/N/A when scoped | CONCUR MET | unknown category fails at `:9219` before any work (test asserts no report, no state.db); `scope.requested_category/categories` `:8850-8851`; `cross_category.available = len(cats_all) > 1` with zeros + explanatory note when scoped (`:8836` area); scoped test pins rows 10, target 6, cross all-0 |
| 7 | `--help` documents both flags; exits after writing; composes with nothing else | CONCUR MET | help output verified firsthand (both flags + entries); dispatch `:9318` after `--export-check` (`:9313`), same standalone family; `--revise --duplicate-report` runs only the audit (pinned test); `--export-check --duplicate-report` resolves to export-check (QAQC probe, both directions) — matches the "like --export-check" contract |
| 8 | Read-only: views/state DB/staging/quarantine bytes unchanged | CONCUR MET | `test_read_only_views_staging_quarantine_state_db` digests the whole out tree before/after: only `duplicate_report.json` appears, DB blob byte-identical. The only other filesystem touch is the transient `<state_db>.lock` (repo-standard run-lock discipline, removed in `finally`) — the DB itself is never opened |

## 4. Firsthand checks

- **Count math re-derived from source, not from the reports.** I traced `_dup_split_from_groups` (`gemma_dataset_harvester.py:8412`), `_aggregate_exact_class` (`:8444`), `_aggregate_near_class` (`:8547`) and `build_duplicate_report` (`:8667`) against the test fixture (`tests/test_duplicate_report.py:101-148`) and independently reproduced every pinned number (see criterion 3). No class can silently under/over-count: exact classes are grouping + inclusion-exclusion (exact by construction); near is the only estimate and its miss/cap/truncation surfaces are all recorded in `scan.near` (`:8881-8889`) and flagged `estimated: true`. PASS
- **Near construction vs reference.** `qa_qc/near_dup_measure.py:28-42` vs `:8353-8380`: same regex, same fallback, same `blake2b(str(k)+"|"+shingle, digest_size=8)`, same 64/16×4/4-token parameters, same bucket cap 60 — the module's `surrogatepass` encoding only hardens lone-surrogate input and is determinism-preserving. The module adds the honesty fields the reference lacks (bucket skips counted, candidate cap + truncation flag). PASS
- **Read model.** `_run_duplicate_report` calls only `build_duplicate_report`, which calls only `_scan_gate_view` (`:8700`) over `<out>/<cat>/{train,eval}.jsonl`; no `HarvesterStateDB`, no `urlopen`, no LLM path — confirmed by reading and by the booby-trap test (green). PASS
- **Atomicity.** `_atomic_write_json` `:3457-3472` = sibling `.tmp` + flush + fsync + `os.replace`; spy test asserts exactly one call with the report path and no surviving `.tmp`. Lock acquire is `O_CREAT|O_EXCL` (`:7320`) with stale-lock takeover; refusal path writes nothing. PASS
- **Battery re-run this session** (commands in §2): dup tests 28/28 green; release-gate split 795 passed/1 skipped/1 deselected exit 0; pyflakes exit 0; help exit 0 with both flags; fixture probe exit 0 with hand-derived counts. PASS
- **r14 parallel_speed samples this session:** 3 isolated red (27.17s/27.40s/28.74s, ratio < 3.0 under load). The module diff hunks (@@ -807, -8274, -9074, -9193, -9312) are provably outside the measured harvest/parallel path (new functions + parser/validation/dispatch only), and the test failed on the unmodified baseline in a prior task; coder/architect/QAQC recorded green samples (in-suite and isolated). Ruling: machine-load flake, not a DUP-CHECK-1 regression; the governing release-gate split is green. PASS (with observation §7)

## 5. Scope / byte-identity / EOL / coverage

- Scope is exactly the handoff §4 change set (`git status --porcelain`, §2 above): 3 modified tracked files (+695/−3 module, two literal-only version pins `tests/test_remediation_r6.py:434`, `tests/test_remediation_r16.py:1078` live10→live11 as the handoff §3 mandated; `SCHEMA_VERSION` stays 9) plus untracked task/evidence files. No deletions, no config change, no `qa_qc/` tooling change (`probe_findings.py` / `near_dup_measure.py` diffs empty), no new dependency (stdlib only), no export-gate/policy/workflow edit — the audit section is purely additive after `_run_export_check`.
- Fences respected: production tree/state DB/candidate never referenced; all my runs used pytest `tmp_path`/session temp.
- EOL: the coder/QAQC report CR=0 on all touched files; I wrote this report LF-only.
- Coverage: not required by the battery; not run.

## 6. Falsification results

Not re-run by me (two independent roles already did): coder and QAQC each ran `git worktree` at `98d807e` + only `tests/test_duplicate_report.py`, both got **27 failed / 1 passed**, failure reason argparse `unrecognized arguments: --duplicate-report` (SystemExit 2) — the right pre-fix reason. The single pass is `test_bad_threshold_fails_loud_before_work[abc]`, which expects `SystemExit` and pre-fix receives the unknown-flag `SystemExit` instead. My concur with the three-role ruling: **not vacuous** — it is an unavoidable artifact of a CLI-boundary test expecting `SystemExit`; it masks nothing (27/28 fail, including both explicit flag-surface proofs). The live10→live11 pin change is honest: the handoff §3 explicitly mandated the bump for observable CLI behavior, and the diff shows exactly the two literal pins. PASS

## 7. Findings (auditor)

No material defects. The QAQC dispositions (all seven judgment items ACCEPT; 31,647-row performance DEFERRED to the architect) are concurred with; the missing per-source legend is correctly classed as a future semantics nit, not a failure.

- [observation] `gemma_dataset_harvester.py:8501-8527` — the exact-class example loop's early exit (`_example_lists_full`) requires the global AND cross-category AND *every* per-category example list to reach the cap; any category with <10 same-category example pairs (the common case, e.g. the fixture's zero-row `gamma`) makes the condition unreachable, so the loop enumerates ALL pairs of ALL dup groups — O(total pairs) — even though the counts themselves are O(groups) via inclusion-exclusion (`:8412`). At candidate scale this is benign (exact/target/header groups are small; the near path is bounded by the 60-row bucket cap), but a single very large duplicate family (thousands of identical rows at 31k scale) would make example generation quadratic, with `_dup_digest(key)` re-hashed per pair. Counts are never wrong; only runtime. SUGGESTION: stop example enumeration after a fixed pair budget independent of the "all lists full" condition.
- [observation] `gemma_dataset_harvester.py:8801-8823` — the report JSON's `sources` block carries pair counts (`internal`, `cross_source`) and row counts (`rows_with_duplicates`, `unique_rows`) side by side with no in-JSON legend; `semantics` (`:8855`) states `pair_scope` for category blocks but not the pair-vs-row distinction for source blocks (it lives in the `build_duplicate_report` docstring `:8685-8688`). Concur with QAQC: an operator reading only `duplicate_report.json` could misread it. SUGGESTION (future iteration): one `semantics.source_blocks` sentence.
- [observation] `gemma_dataset_harvester.py:8770` — the `scan.near.note` calls `near` "a lower bound on true pairs >= threshold"; the coordinate-agreement estimate can also *overestimate* similarity (the base/HI estimate of exactly 1.0 on a 420-shingle set with one changed token is a disclosed 64-hash signature collision, reproduced by my probe run). Both directions are disclosed (`estimated: true`, `semantics.near`, coder report §7.1), and the over-inclusion direction is the safe one for review triage. Not a defect.
- [observation] Truncation honesty at scale is in place but worth restating for the operator: if the 2M candidate cap ever bites (`:8750`), `candidates_truncated: true` is recorded in `scan.near` and the one-line console summary does not mention it — a truncated near result must be read as incomplete via the scan block, not the log line. The scan block is the authoritative surface; no change required.
- [observation] r14 `parallel_speed`: my 3 isolated samples this session were red (ratio < 3.0 under current box load, 27.2-28.7s) while coder/architect/QAQC recorded green samples and the test also failed on the unmodified baseline earlier; the DUP-CHECK-1 diff hunks are all outside the measured harvest path. Flake, not regression; release-gate split (`-m "not parallel_speed"`) green at 795/1s/1d in my run.
- [observation] 31,647-row near-hash cost remains minutes-scale (per-shingle × 64 blake2b; probe: 1,200 rows / 21.3s with 25-line codes) — correctly DEFERRED to the architect for the fenced candidate run; the audit itself stays read-only and lock-guarded at that scale.

## 8. Open flags for the next role

- Architect: run `--duplicate-report` on the production candidate (31,647 rows; five unverified sources' 2,310 rows included) after this gate; read `scan.near` (candidate cap / bucket skips / truncation) alongside `totals`, and remember the classes overlap and must not be summed (`semantics.classes_overlap`).
- Future iteration (optional, non-blocking): per-source pair/row legend in the report JSON (§7 observation 2); example-loop pair budget (§7 observation 1).
- The promotion-review semantics the report must support are all present: within-source (`internal`, per-class), across-source (`cross_source`, per category/source), across-category (`cross_category`), and the 70-header train/eval overlap ruling maps to `header` pairs in `same_source_cross_split` / `cross_source_cross_split` per category.

## 9. === HANDOFF RETURN ===

```
=== HANDOFF RETURN ===
TASK: DUP-CHECK-1 | ROLE: AUDITOR | ITERATION: 1 | VERDICT: APPROVE
PROVIDER_SUBSTITUTION: opencode/mistral-large-4 executed in place of
  mistral/mistral-large-latest (configured mistral key rejected with
  "Invalid API Key"); same Mistral Large 4 family; independence from the
  coder (Qwen) and QAQC (GLM) intact
BATTERY_THIS_SESSION: pytest tests/test_duplicate_report.py -q -> 28 passed
  (20.88s); pytest tests -q -m "not parallel_speed" -> 795 passed, 1 skipped,
  1 deselected (101.19s, exit 0); r14 parallel_speed isolated x3 -> red
  (27.17/27.40/28.74s, ratio < 3.0 under load; known machine-load flake, failed
  on the unmodified baseline before; diff hunks @@ -807/-8274/-9074/-9193/
  -9312 are all outside the measured harvest path) — not a regression;
  pyflakes exit 0; --help exit 0 with both flags; fixture probe exit 0 with
  hand-derived counts (near @1.0=15, @0.9=21; base/mid 0.953125, base/lo
  0.296875; scan rows 12, skips {MALFORMED_JSONL:1, NON_OBJECT_RECORD:1})
FIRSTHAND: re-derived every pinned fixture count from the code
  (_dup_split_from_groups :8412 inclusion-exclusion algebraically correct;
  per-source internal C(n,2) / cross n*(g-n) :8485-8491; unique_rows via
  involved_any union :8804-8822) — target 10 {3,3,3,1}, header 4 {1,1,1,1},
  near 21 {10,5,5,1}, exact 1 {1,0,0,0}, cross_category {0,4,0,6}, src_a
  internal {1,6,1,15} cross {0,4,2,6} unique 1 — all match; near construction
  :8353 verified identical to qa_qc/near_dup_measure.py (64/16x4/4-token/
  blake2b f"{k}|{shingle}" d8, bucket cap 60) plus honesty fields; read model =
  _scan_gate_view only :8700, no state DB/network/LLM (booby-trap test green);
  atomic write = _atomic_write_json :3457-3472 (tmp+fsync+os.replace, spy
  test); lock O_EXCL :7320, mode "duplicate-report", RUN_EXIT_LOCKED=2 with
  no report on refusal; dispatch :9318 after --export-check :9313; scope
  unknown-category fail :9219 before work; threshold validation :9196
JUDGMENT: criteria 1-8 CONCUR MET; QAQC dispositions concurred (7 ACCEPT,
  31,647-row perf DEFERRED to architect); falsification 27/28 at 98d807e
  sound, single pre-fix pass (bad-threshold[abc] SystemExit artifact) ruled
  not vacuous — masks nothing; live10->live11 pin honest (handoff-mandated);
  scope exactly the handoff change set, no gate/probe/config change, no new
  dependency; docstrings match behavior; no false canonical sentence
FINDINGS: no [material] findings — APPROVE. [observation]
  gemma_dataset_harvester.py:8501-8527 exact-class example loop can enumerate
  O(all pairs) when _example_lists_full is unreachable (counts unaffected);
  :8801-8823 sources block lacks an in-JSON pair-vs-row legend (docstring
  :8685-8688 only; QAQC nit concurred); :8770 near "lower bound" note —
  coordinate-agreement can also overestimate (HI 1.0 collision, disclosed);
  :8750 candidate-cap truncation visible only in scan.near, not the one-line
  log; r14 flake samples noted above; 31k-row near hashing minutes-scale
  (deferred)
NEXT: architect runs the audit on the fenced production candidate and reads
  scan.near alongside totals; optional future iteration adds the source-block
  legend and an example-loop pair budget
EVIDENCE: this report; qa_qc/reports/DUP-CHECK-1_iter1_{coder,qa,orchestrator_verify}.md;
  qa_qc/reports/DUP-CHECK-1_fixture_probe.py (exit 0 this session)
=== HANDOFF RETURN ===
```
