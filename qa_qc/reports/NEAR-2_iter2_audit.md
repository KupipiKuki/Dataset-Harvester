# NEAR-2 iteration 2 — AUDITOR report

Repo: `O:\Data\Programming\Github\Dataset Harvester`. Base commit `cb5d1ca`.
Inputs: iteration-1 audit (this auditor), iteration-2 coder delivery (appended section in
`qa_qc/reports/NEAR-2_iter1_coder.md` lines 208-256), iteration-2 QA verification (appended
section in `qa_qc/reports/NEAR-2_iter1_qa.md` lines 469-641), the current module diff, the
full test file, and first-hand mutant reproduction (below).

TASK: NEAR-2 (iteration 2)
VERDICT: APPROVE

---

## 1. Required-change closure (each verified first-hand by this audit)

| Iteration-1 REQUIRED-CHANGE | Status | Evidence |
|---|---|---|
| RC1 scar-state test, both orderings | **CLOSED** | `test_scar_state_migrated_v5_conflicting_claims` (tests/test_remediation_near2.py:365-428): fresh DB, both exact shas pre-claimed with OPPOSITE splits via real `claim_content` calls, empty `canonical_owner`, owner-first AND variant-first halves; asserts unification to the FIRST-SEEN claim's split (line 413), stale claims survive unconsulted (415-416), count 2 (404), second compaction byte-stable via `read_bytes()` compare (423-427), owner row == first-seen sha (418-421). |
| RC2 crash-window convergence test | **CLOSED** | `test_crash_window_claim_without_content_index_converges` (:431-467): seeds `claim_canonical_owner(K, O_sha)` with no content claim (445 asserts the seed shape); V-only compaction asserts `lookup_content(O_sha) is not None` AND `lookup_content(V_sha) is None` (452-453) — pins the claim at the OWNER sha; owner returns, re-compact asserts one shared split and unchanged owner row (460-465). |
| RC3a subplan acceptance re-scope | **CLOSED** | `COMPLETION_SUBPLAN.md:414` now reads "acceptance re-scoped 2026-11-30 … 0 same-canonical-key cross-split pairs (the 9 formatting pairs); the 60 token-differing residual is documented and handed to NEAR-3" — consistent with lines 388-391. |
| RC3b NEAR-1 DONE wording | **CLOSED (at this gate)** | The "NEAR-2 … DONE 2026-11-30" entry (line 61) now matches the actual gate outcome; it must not be committed before this APPROVE (it is not, yet). |
| RC3c R-16 growth note | **CLOSED** | `gemma_dataset_harvester.py:2236-2238` enumerates "content_index / content_category / canonical_owner rows — one per distinct content sha (or canonical key) ever claimed". Accurate. |

## 2. Independent verification (auditor, first-hand, iteration 2)

1. **Battery**: `python -m pytest tests -q` → **661 passed, 1 skipped in 72.90s** — reproduced.
2. **Mutant A2 (own-claim precedence) — reproduced exactly**: TEMP sandbox (module + tests +
   qa_qc + configs copies; sandbox full suite 661/1 at baseline after qa_qc was included).
   Patch: own `lookup_content` consulted first, owner claim as fallback (the precise
   "exact-sha wins, canonical only for unclaimed" refactor named in the iteration-1 audit).
   Result: **1 failed, 660 passed, 1 skipped — ONLY the scar test**, failing at the line-413
   unification assert. The new tests are the unique suite-wide guard for this regression
   class, confirmed empirically by this audit, not just QA's.
3. **Mutant B (own-sha claim in the absent branch) — reproduced exactly**: patch
   `claim_content(owner_sha → content_sha)` in the absent branch. Result: **1 failed,
   660 passed, 1 skipped — ONLY the crash-window test**. The restored sandbox reproduces
   661/1 and the repo module itself was verified unmutated (routing block + diffstat below).
4. **Module diff is comment-only since iteration 1**: diffstat 165 → 172 changed lines
   (+7 = the growth-note hunk rewrap only); the compaction routing block is functionally
   identical to iteration 1; `SCHEMA_VERSION = 6` and `HARVESTER_VERSION = "0.9.0-live5"` unchanged;
   no mutant residue in the repo module.
5. **Corpus and DB untouched by iteration 2** (re-run of the iteration-1 probe): train
   90B6BDA1…, eval 9ECF2A59…, quarantine 1298B0FA… — byte-identical to the iteration-1
   values; 13,657 records (12,307/1,350); 13,636 canonical groups with **0 straddling**;
   empty train/eval exact-sha intersection; `user_version=6`; **0 dangling owner rows**;
   owner-key / owner-code integrity 0 mismatches.
6. **Collateral pins**: r6/r13/r15/r16 diffs unchanged from iteration 1 (same stat: 2/2/4/2
   lines); the four mandated files carry exactly the declared literal/set adaptations.

## 3. Findings

FINDINGS:

1. **[material → closed] Both iteration-1 gaps are properly fixed and are the UNIQUE
   guards.** The mutant reproduction above is the decisive evidence: under A2 nothing else in
   the 661-test battery fails, and under B nothing else fails. The tests pin the INVARIANT
   (routing authority = canonical owner; claim made at the owner sha; first-seen-in-sorted-
   filename precedence; content_index append-only), not the scenario surface. Bucket-
   independence holds: the scar test's expected splits come from SEEDED claims, not hash
   buckets, so it survives future changes to `is_eval_holdout`/ratio; the crash test's "eval"
   expectation is guarded by the module-level tripwire asserts (lines 52-55) that fail
   loudly at import if the counterfactual buckets drift.
2. **[observation] Order-encoding is robust, not fragile.** Staging order is defined by sorted
   staging FILE names (`_corpus_staging_files`, line 2297-2299); the tests encode first-seen via
   `org/a_*` vs `org/z_*` ids, and `_staging_stem` prefixes with the sanitized id, so the sort is
   letter-anchored and cannot be flipped by the trailing id-digest. The `_stage` call order is
   irrelevant, as the coder's note states — correct.
3. **[observation] "Stale claims survive unconsulted" is a DB-contract pin, not a tautology.**
   Lines 415-416 assert `content_index` rows were never rewritten — pinning the R-4 append-only
   guarantee (an implementation could otherwise "fix" the scar by rewriting the variant's
   claim, breaking "claims never rebuilt or purged"). It is not the mutant-killer assertion
   (QA honestly names 413/452 as those), but it closes an adjacent weakening vector at zero
   cost. Meaningful, as asked.
4. **[observation] Remaining unpinned partial states — assessed immaterial.** (a)
   Cross-category canonical claims: same global table, single routing choke point; verified
   working by both iteration-1 and this audit's synthetic probes; the QA category passes will
   exercise it in anger. (b) Reintegration/`--revise` pre-claims (line 3433): the revise path
   claims exact shas with the record's own bucket, but the same-run compaction re-routes
   everything through the owner — the scar test's DB shape IS this pre-claim state, so the
   class is covered. (c) Purge/stale-owner: canonical rows for vanished owners persist by
   design (never purged, now documented at 2236-2238); routing stays deterministic because
   `content_index` is never purged either. No invariant weakens in any of the three.
5. **[observation] Scope discipline held**: iteration 2 touched exactly two test functions
   (+7 module comment lines); all 16 pre-existing near2 tests keep their line numbers (purely
   additive insert); no version/schema/behavior change; tree audit clean once the
   orchestrator-owned files are declared (same pre-existing condition as iteration 1).
6. **[observation] Cycle-hygiene nits (non-blocking).** (i) Iteration-2 evidence rides as
   appended sections inside the iteration-1 report files rather than the
   `NEAR-2_iter2_{coder,qa}.md` convention used by TEST-1 — acceptable, but the cycle log row
   should name the sections. (ii) The documented falsification figure is still the 17-test
   run; both new tests fail at `cb5d1ca` by construction (they call
   `claim_canonical_owner`/`lookup_canonical_owner`, absent at base), so the claim holds, but the
   record should be re-run. (iii) The file header's "Layers pinned here" list was not
   updated and the two compaction-state tests sit under the section-4 "end-to-end" banner —
   cosmetic.

## 4. Suggestions

- At commit time (or start of the QA-category cycle): re-run the `cb5d1ca`-worktree
  falsification with the 19-test file and record "19 failed / 0 passed" in the cycle log;
  add the formal cross-category canonical test (both are minutes, and the QA passes are next).
- NEAR-3: state the acceptance universe (meter-candidate pairs vs full enumeration —
  iteration-1 audit F4) and seed LSH ownership precedence from `canonical_owner` so approximate
  ownership inherits rather than competes with first-seen.
- Final audit addendum should carry the two order-dependency notes: DB-rebuild multi-member
  groups are staging-order-sensitive (first-seen precedence), and the crash-window claim's
  provenance attributes to the claiming variant (rare, convergent, disclosed).

## 5. Bottom line

Both iteration-1 required tests exist, pin the right states, and were empirically proven by
this audit to be the suite's unique guards for their respective defect-class mutants
(A2 → only the scar test fails; B → only the crash test fails; 660/1 otherwise). The
iteration-2 change is exactly test + comment scope; corpus, DB, schema and version are
untouched and re-verified byte-for-byte. All three commit-gate directives are satisfied.

APPROVE — NEAR-2 may be marked DONE.
