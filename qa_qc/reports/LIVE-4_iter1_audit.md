# LIVE-4 + DOC-2 - iteration 1 - auditor report

Date: 2026-11-29. Base commit: `5412a79`. Inputs: coder report
`qa_qc/reports/LIVE-4_iter1_coder.md`, QAQC report `qa_qc/reports/LIVE-4_iter1_qa.md`,
the full working-tree diff, both task specs (LIVE_WORK_PLAN / COMPLETION_SUBPLAN
section 9, LIVE-4/DOC-2 rows), LIVE_RUN_NOTES findings 2-3.

Independent verification executed (firsthand, not inherited): `pytest tests -q` ->
637 passed, 1 skipped (57.96s); pyflakes -> 0; probes -> 0/13 default exit 1;
`--expect-fixed` sentinel -> exit 0; tree audit (with r9 in --expect) -> PASS
(scope/byte-identity/EOL). Own adversarial probe
(`qa_qc/reports/LIVE-4_iter1_audit_probe.py`): direct zero-candidate call without
run(), end-to-end `run()` zero-discovery, two-call repetition, pathological
2000-char/newline query with a partial-outage source.

TASK: LIVE-4 + DOC-2

VERDICT: APPROVE

(Finding 1 is a COMMIT-GATE reword directive per the LIVE-1 F1 precedent - it does
not reject the iteration; the cycle may mark DONE once the two comment lines land.)

## FINDINGS

1. [material -> commit-gate reword, NOT an iteration reject] Truthfulness
   (R-11-RC1 class; QA O1 confirmed). Module docstring `:163-166` still claims
   "library paths emit nothing (the R-14 coordinator/worker print-safety contract is
   preserved and strengthened: no thread class logs at all)". With LIVE-4 this is
   false twice over: (a) `harvest_category` - a named library path - now logs at
   `:4281`, and (b) probe A shows a direct library caller WITHOUT run() still
   receives the line on stderr via logging lastResort (WARNING+ with no handlers is
   standard logging behavior). The coder amended the identical claim in the R-16
   comment at `:729-736` (deviation D3) but the docstring twin was missed; the base
   file carried both claims, so D3's own rationale applies. Fix at commit: one
   docstring line naming the sole documented exception (coordinator-thread, never a
   worker), e.g. "library paths emit nothing but for the documented harvest_category
   LIVE-4 zero-candidate WARNING (coordinator thread, post-discovery-join,
   pre-row-loop-pools; a bare library caller sees it on stderr via logging
   lastResort)". Same class and precedent as LIVE-1 F1 (APPROVE + commit-gate
   directive, `qa_qc/reports/LIVE-1_iter1_audit.md` finding 1, cycle_log LIVE-1).

2. [observation] "emitted before any pool exists" (`:734`, branch comment
   `:4264-4265`) is literally imprecise: with --workers > 1, `fetch_top_datasets`
   (`:4213`) already creates a transient discovery pool (`:3832` -> `_run_jobs` ->
   ThreadPoolExecutor `:3732`) which the branch runs AFTER. The load-bearing claim -
   coordinator-thread only, no worker thread ever logs, the row-loop pools never see
   it - is TRUE (the executor context manager joins before fetch returns; the branch
   at `:4270` precedes the pools at `:4400`/`:4486`). Suggest rewording to "after the
   discovery pool has joined, before the row-loop pools exist" in the same commit
   gate. No double-warning vector: probe B -> exactly one line in a full run();
   probe C -> exactly one line per zero-candidate call (2 calls = 2 lines, by
   design); run() has no category-level retry.

3. [observation] LIVE-4 branch placement and semantics - root-cause-correct. After
   the M-3 abort (`:4239-4248`, which owns the all-fail case), before the staging
   heal (`:4291+`): the answering-but-empty contract gap (zero results != failure,
   the R-12 ruling) is closed at the single discovery consumer - harvest_category is
   called only from run(); revise_category has no discovery phase, correctly
   untouched. `cat_cfg["search_query"]` is already read at `:4215` before the
   branch, so the f-string at `:4273` adds no new KeyError surface. The partial-
   error tail joins `summary["discovery_errors"]` (`:4220-4223`), the same canonical
   sanitized strings the manifest carries - console and manifest cannot disagree
   (R-16 pairing kept). Probe D: pathological query ("a\n"x10 + "b"x2000) -> exactly
   one 800-char line, no fake line survives; bounded truncation drops the
   partial-error tail in that extreme, but the full errors stay in
   summary["discovery_errors"] - the right trade (R-16 discipline), disclosed in
   coder RISKS. `HARVESTED`-vs-zero invariants: no raise, exit 0 (probe B1 rc=0).

4. [observation] Sparse-flag semantics verified clean. Set ONLY at `:4282`; absent
   on the non-empty path (C3 + base-vs-new key/value diff {} per QAQC section 2);
   never reaches per-dataset entries (`_category_manifest_entries` is DB-derived).
   Probe B: through a real run(), `manifest["categories"][0]["discovery_empty"] is
   True`, exit 0, every other key keeps its shape. Riding the verbatim categories
   list is the established pattern (schema_cache_hits/misses per R-13,
   max_chars/freshness_strategy per G4); no consumer in the repo pins an exact
   category-summary key set on the zero path and the full suite is green. Taxonomy
   frozen at 11, exit codes and discovery_errors semantics untouched (C1/C2/C4 +
   probes).

5. [observation] DOC-2 note is factually accurate against the code, checked
   line-by-line: event counter at `:4729` (summary += 1 per quarantined record) and
   per-dataset value at `:4903`; quarantine materialization dedups via
   `_record_content_sha` -> `_content_sha256(full_code)` at `:2647-2655` / `:2247` /
   `:2107`; first-kept-record semantics match `:2652-2654`; the anchor 6,680 ->
   4,745 matches `live/LIVE_RUN_NOTES.md:220-224`. One constant (`:5305-5314`),
   exactly two emissions (revise `:5874`, harvest `:5929`) - identical text by
   construction, no divergence vector. The new key sits at the fixed end position
   beside scan_semantics, the pattern the R-16 scan_semantics precedent established.
   Cosmetic: "first owner wins" is content_index vocabulary (`:2613-2616`); for the
   quarantine queue it means first-seen-record wins - harmless near-homonym, keep.

6. [observation] The r9 pin edit is additive, pin-preserving.
   `assert list(snap) == [...]` stays exact-equality; no assertion softened or
   removed; strictly STRONGER than base - a future manifest-key regression (added,
   removed, or reordered) still fails, now including quarantine_semantics. QAQC's
   removal proof (delete the emission -> pin fails with exactly one missing item) is
   the right evidence. The out-of-fence edit was genuinely forced by the DOC-2
   requirement (the prompt's --expect list missed it), disclosed as D1, minimal
   (one list element + comment), and precedent-consistent (the documented R-16
   scan_semantics adaptation lives in that very test). Accepted.

7. [observation] Test adequacy: the six tests pin the INVARIANT, not the probe -
   one-warning-line counting, the full zero-counter baseline set, discovery_errors
   passthrough, the 2-of-3 vs 3-of-3 branch boundary (C4 contrast leg), flag absence
   on the normal path (C3 contrast leg), manifest equality against the constant plus
   the four semantic substrings and both writers (C5/C6). Negative space is covered
   on every LIVE-4 branch; falsification at 5412a79: 6 failed / 0 passed,
   independently re-run by QAQC with identical counts. One gap worth a line later:
   no TEST pins "no per-dataset entry carries discovery_empty" (QA proved it via
   probe only) - natural add when this file is next touched.

8. [observation] Scope/invariants: the diff is 7 hunks, all inside the two briefs;
   no corpus-affecting code is touched (the LIVE-4 branch gates on empty candidates,
   so it cannot fire on a data-producing path - an idempotent re-harvest of the
   LIVE-3 corpus is bit-identical); leak-free splits / freshness / provenance /
   idempotent re-harvest untouched; probes byte-identical (tree-audit byte-identity
   PASS); version triple (`:187`/`:680-682`/`:698`) plus r6:434 + r16:1076 are
   consistent at "0.9.0-live4". The literal "WARNING " token in the message body
   (QA O2) is deliberate - the console formatter is "%(message)s" - and fits the
   operator-signal goal.

## COMMIT-GATE DIRECTIVES (non-blocking, land with the task commit)

1. Reword module docstring `:163-166` to name the LIVE-4 sole exception (Finding 1).
2. Reword "before any pool exists" at `:734` and `:4264-4265` to "after the discovery
   pool has joined, before the row-loop pools exist" (Finding 2). Comment-only.
3. Record both in the cycle_log LIVE-4 entry alongside the D1 r9 collateral.

## SUGGESTIONS

- If a future live pass deliberately runs a known-empty query (parked category), the
  warning line is the config-bug detector and the sparse `discovery_empty` key is the
  machine-readable twin - worth one ops-notes line so nobody "fixes" the sparseness
  by always emitting the key.
- When the code_fence_policy or an ops-docs follow-up lands, fold in the Finding 7
  test line (per-dataset entries never carry discovery_empty) and consider a pin
  against silently rewording _QUARANTINE_SEMANTICS_NOTE's anchor numbers.

## VERDICT

APPROVE. LIVE-4 closes the silent-zero observability gap at its root (the single
discovery consumer, the correct branch boundary, a sanitized bounded
coordinator-only line, a sparse machine-readable flag) with exit codes, taxonomy
and discovery_errors semantics provably unchanged. DOC-2 documents the
events-vs-queue distinction accurately at the existing semantics-note surface,
symmetrically from one constant. The one out-of-fence edit is minimal, disclosed,
and provably pin-preserving. The only material finding (the stale docstring claim,
QA O1) follows the LIVE-1 F1 precedent as a commit-gate reword - two comment lines,
no behavior, no test.

VERDICT: APPROVE
