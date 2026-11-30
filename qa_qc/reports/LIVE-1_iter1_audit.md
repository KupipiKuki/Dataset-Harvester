# Auditor report - LIVE-1 (iteration 1)

TASK: LIVE-1
VERDICT: APPROVE

Base: `12e46db` (R-16 closure) / HEAD `555ef7e`. Auditors firsthand evidence:
`python -m pytest tests -q` -> 619 passed, 1 skipped (exit 0).
`python qa_qc/probe_findings.py --expect-fixed` -> 0/13, SENTINEL exit 0.
Corrected `qa_qc/tree_audit.py ...` -> TREE AUDIT: PASS, exit 0 (D2 upheld).
Independent helper boundary probe (25 shapes incl. adversarial + timing) - all
results consistent with the declared contract and with QAQC's 34/35.

## FINDINGS

1. [material - commit-gate reword, NOT an iteration reject] Two freshly written /
   directly invalidated comments in `gemma_dataset_harvester.py` contradict the
   shipped code, in the R-11-RC1 truthfulness family the cycle has rejected before:
   (a) :677-679 - "the version bump is also the documented re-qualification lever
   for the HARVESTED_EMPTY live rows". FALSE as a mechanism: HARVESTER_VERSION
   appears only in the manifest writes (:5756/:5804) and is consulted by NO
   eligibility path - `needs_harvest` (:1009-1043) keys solely on
   (sha, last_modified) + status family. HARVESTED_EMPTY rows are re-eligible by
   construction (COUNT-CAPPED, :499-511); the rows that actually need a lever -
   `iamtarun`/`jtatman` at HARVESTED, holding 27 fenced quarantine records - are
   NOT re-qualified by the bump and need the explicit --recover/DELETE-row owner
   step (LIVE_WORK_PLAN "Live re-run", the "either/or" collapses to delete-only).
   If the owner believes this comment the flytech recovery still works (by
   accident, via count-capped re-eligibility) but the other two silently stay.
   (b) :187 - the module docstring still asserts "HARVESTER_VERSION is 0.9.0-r16",
   falsified by the constant bump at :682. Both sites are in the permitted file;
   per the R-13 precedent (auditor APPROVE, doc-only rewordings directed into the
   commit, applied), the orchestrator must correct both lines IN THE LIVE-1 COMMIT
   before the cycle books DONE. Suggested text for (a): "the recovery lever for the
   live rows is their eligibility status, not this marker: HARVESTED_EMPTY
   re-attempts on its own; the two HARVESTED rows need an explicit --recover /
   DELETE-row before the re-run."

2. [observation] Layer correctness is right. The strip sits at the single
   input-boundary choke point (:1738), proven to precede both the raw-code slicing
   branch (`slice_python_functions` :1744) and record construction (:1773); the
   freshness verifier (:4623), dedup/hash (:4592), presence claim (:4716) and
   staging writes (:4693-4695) all consume only the normalized record. No second
   consumer of the raw target exists: `header_col`/`test_col` are deliberately not
   stripped (headers are prose; `unit_tests` are stored, never executed). Putting
   it in the verifier instead would have left the stored corpus fenced - this is
   the root-cause placement, not a probe-passing patch. The `--revise` queue reads
   PERSISTED pre-LIVE-1 records and the codemod never re-strips: correct boundary
   (revise is a deprecation work queue; fence recovery is re-harvest's job per the
   plan's owner step; flytech's quarantine staging file is whole-file overwritten
   at the same (ds_id, sha) on re-run).

3. [observation] Invariants hold. No leak vector from the hash unification:
   pre-LIVE-1, fenced python records failed freshness at :4624 BEFORE any
   `claim_content`/presence write, so no fenced twins ever entered
   content_index/category_occurrence - the existing 196-record corpus is
   unfenced-text-only and byte-stable (helper is a no-op without a pair, proven
   firsthand incl. unfenced CRLF). Post-fix, fenced and bare forms of one code
   map to ONE sha -> split ownership and per-category dedup are strengthened, not
   weakened. Re-harvest idempotence unaffected (self-presence rewrite operates on
   the same clean shas).

4. [observation] D3 boundary decisions all stand as adjudicated. (a) lone "```"
   -> "": the discarded input is not valid code in any category (pre-fix: python
   quarantined it verbatim, passthrough categories would have STORED backtick
   garbage); dropping strictly improves corpus hygiene, no legitimate record can
   consist of a bare fence line pair alone. (b) first/last non-blank anchoring is
   the brief's literal contract; the CommonMark divergence (info-meta fences like
   "```python title=x" never strip - verified) keeps such rows quarantined rather
   than mis-stripping; live evidence shows plain ```python/``` forms only. (c)
   whitespace-only body -> "   " (truthy) is what the binding .strip("\n") rule
   mandates; QAQC OBS-1 is confirmed real but impact-bounded: sha256("   ") is
   constant, so at most ONE whitespace record per category can ever land (all
   repeats dedup), it passes freshness legitimately (empty Module), and unfenced
   whitespace-only targets stay dropped. Not a LIVE-1 defect; symmetry would be a
   `code_fence_policy` follow-up (the option LIVE_RUN_NOTES finding 2 itself
   sketched).

5. [observation] Tests pin the invariant, not the probes. Criterion coverage 1:1,
   with genuine negative cases (opener-only, trailing-fence-no-opener, trailing
   prose, internal + nested fences, 4-backtick, CRLF no-pair, empty/whitespace
   inputs) and a byte-identity harness (`_qa_record`, :80-90) built independently
   of the code under test - falsification at base (10F/0P, both parties,
   hash-verified base conftest) proves non-vacuity. Gaps recorded, non-blocking:
   no end-to-end harvest-loop scenario (fenced row through dedup/presence on a
   re-harvest at unchanged sha), no D3c pin, and the file's "C10" is the
   helper-purity test while acceptance-C10 is the battery+falsification pair.

6. [observation] Craft/coherence. `_strip_code_fence` (:1673) vs pre-existing
   `_strip_code_fences` (:344, schema-JSON): distinct, plural untouched, names
   brief-mandated; the base-commit AttributeError ("Did you mean...") shows the
   confusion hazard is live - a one-line cross-reference in either docstring is
   cheap insurance. `_ROW_LINE_SPLIT_RE` genuinely mirrors :1539 (verified
   identical pattern); comments match behavior (except Finding 1); no dead code;
   no module-docstring LIVE-1 bullet (per-task bullet is the R-12/R-13/R-16
   pattern - fold into a future doc pass; PROJECT_STATE_HANDOFF.md:10 now stale,
   file is §8-forbidden - doc-refresh task).

7. [observation] Risk surface clear. Regexes anchored, char classes mutually
   exclusive - no backtracking (2MB target ~24 ms; pathological near-fence lines
   ~3 ms, firsthand). No new try/except, no silent drops beyond the []-on-empty
   rule already governing blank targets. Windows/EOL: tree audit EOL PASS, LF
   discipline kept.

## REQUIRED-CHANGES
(none - the Finding 1 comment reword is a COMMIT-GATE directive to the
orchestrator per the R-13 precedent, not a coder re-iteration: the code, tests
and scope are exactly right and prose-only fixes ride the LIVE-1 commit.)

## SUGGESTIONS
- Orchestrator: apply the two comment corrections (:677-679, :187) in the LIVE-1
  commit before bookkeeping; re-run r6/r16 pins not affected (literals unchanged).
- Owner live step: do NOT rely on the version bump - run
  `--recover iamtarun/python_code_instructions_18k_alpase` /
  `--recover jtatman/python-code-dataset-500k` (or DELETE the two rows) so all
  three state rows re-qualify; expect the 130-record quarantine to drop on
  re-harvest (same-(ds_id, sha) staging overwrite).
- Future: `code_fence_policy` config knob (LIVE_RUN_NOTES suggestion) would close
  D3b/D3c residuals and the info-meta gap in one coherent surface; add the
  D3c-whitespace pin then.
- Doc-refresh task: PROJECT_STATE_HANDOFF.md:16 version line + module docstring
  LIVE-1 bullet at next first-touch pass.
