# NEAR-2 iteration 1 — AUDITOR report

Repo: `O:\Data\Programming\Github\Dataset Harvester`. Base commit `cb5d1ca`.
Inputs read: task row + owner re-scope resolution (prompt), `qa_qc/reports/NEAR-2_iter1_coder.md`,
`qa_qc/reports/NEAR-2_iter1_qa.md`, the full module diff, all four collateral test diffs,
`tests/test_remediation_near2.py` (17 tests), the NEAR-1 report revision, `qa_qc/cycle_log.md`,
the `COMPLETION_SUBPLAN.md` decision table. Independent evidence run by this audit (below).

TASK: NEAR-2
VERDICT: REJECT

---

## 1. Independent verification performed (auditor, first-hand)

| Claim | Method | Result |
|---|---|---|
| Battery 659 passed / 1 skipped | `python -m pytest tests -q` | **659 passed, 1 skipped in 70.97s — reproduced** |
| Meter 69 → 60, no records lost | `python qa_qc/near_dup_measure.py` on the backup dir and the live corpus | backup **69**, live **60**; records 13,657 / candidate_pairs 4,303 / pairs_ge_0.9 94 identical on both sides — **reproduced** |
| Same-canonical-key cross-split = 0 (the re-scoped acceptance) | full-enumeration group check over live `train.jsonl`+`eval.jsonl` via `gh._canonical_content_key` | 13,636 groups, **0 straddling** — stronger than "0 in the meter sample": zero in the entire corpus |
| Exact-split leak check | train/eval exact-sha set intersection | **empty intersection** |
| quarantine byte-identity | `Get-FileHash` backup vs live | both `1298B0FA…31C44` — **reproduced** |
| DB state | direct sqlite reads | `user_version=6`; **13,636** `canonical_owner` rows == group count; **0 owner rows without a content claim** (no crash scar in the live DB); for every owner row, key(owner_code) == registered_key; **every materialized record sits on its owner's claimed split** |
| Legacy conflict-claim state (the v5 scar) | synthetic: both exact shas pre-claimed train/eval, no canonical rows, one compaction | **unifies** — non-owner record moves despite its own claim; owner keeps its split; counts preserved |
| Crash window (canonical row, owner content claim absent) | synthetic: pre-seed owner, corpus holds only the variant | **convergent** — the owner sha (not the variant sha) is claimed; when the original owner record re-enters staging both sit in one split; second compaction stable |
| Cross-category routing | synthetic: python owner claims train; chemistry variant staged later | variant follows the python owner's split; the variant never claims its own sha |
| Ownership precedence | synthetic: variant file sorts first | the **first-seen-in-sorted-staging-order** record claims the key even when an older conflicting claim exists for its peer — first-seen, not oldest-claim, wins |
| Collateral pins | `git diff` of r6/r13/r15/r16 | r6:434 + r16:1076 version literals only; r13:856 single literal; r15:1371 stays an **exact set equality** with the mandated table added and the byte-identical row compare intact — **non-weakening, as declared** |

## 2. Findings

FINDINGS:

1. **[material] The suite never pins the scar state that WAS the defect.** All compaction
   tests run against a fresh `HarvesterStateDB` in which the variant never owns a
   `content_index` claim. The real 69-pair leak existed precisely because legacy DBs hold
   *conflicting per-exact-sha claims* — the state my synthetic test above exercised. None of
   the 17 tests stages it. A realistic regression — resolving the record's own
   `lookup_content(sha)` *before* the owner's claim (an "exact-sha wins, canonical only
   for unclaimed" refactor, or a reordering during SPLIT-1's module move) — passes all 17
   tests and silently un-fixes every migrated v5 database. Verified by mutation reasoning: in
   `test_compaction_routes_variant_into_owner_split` the variant's own claim is
   deliberately absent (line 265 even asserts it), so own-claim-first is observationally
   identical on every fresh-DB test; in `test_compaction_keeps_unique_record_prechange_split`
   the record IS the first claimant, so the two orderings coincide there too.
   (tests/test_remediation_near2.py)
2. **[material] The disclosed crash-window convergence claim is unpinned.** The absent-claim
   branch claims `owner_sha` (gemma_dataset_harvester.py:2786) — the subtle half of the
   fix. A mutant that claims the iterated record's own `content_sha` there is
   indistinguishable from correct on all 17 tests (first-seen case: owner_sha == content_sha),
   yet leaves a stranded variant whose peer can later claim its own opposite bucket — the
   exact same-key cross-split leak, via the claim_canonical_owner → claim_content commit
   window the coder itself flags. My synthetic recovery proves the shipped code converges;
   nothing in the suite keeps it convergent. (gemma_dataset_harvester.py:2776-2786)
3. **[observation] Invariants verified intact at mechanism level.** No record deletion
   (13,657 both sides, multiset equal per QAQC), unique records provably keep their split
   (single-member group means owner == self, so its own claim is consulted verbatim), exact
   dedup guard untouched, presence rows keep each record's own sha (line 2790), quarantine
   untouched (byte-identical), no new materialization path bypasses canonical routing (staging
   is the only write path; compaction is the sole split authority — lines 3568/4441/5060; the
   harvest-row-loop claim at 4891 is a pre-claim for staging order only and is healed by the
   following compaction). Cross-category ownership is global by construction and strengthens,
   not weakens, leak-freeness.
4. **[observation] Decomposition wording is accurate but has two readings.** Full-enumeration
   same-key cross-split record pairs in the backup are **17** (4 straddling groups, Cartesian
   within groups); the coder/QA "9" counts only pairs inside the meter's 4,303-pair candidate
   sample. Both statements are true and consistently used ("9 of the 69 measured pairs"), and
   the "after" side is 0 under **both** readings (audit-verified corpus-wide). For NEAR-3's
   acceptance wording, state which universe is counted.
5. **[observation] First-seen precedence, not oldest-claim.** In a fresh DB the group's split
   follows the staging file sort order, not the pre-existing conflicting claim (my synthetic:
   variant file sorting first moves the whole group to the variant's eval claim). On the
   sticky live DB this is moot and re-compaction reproducibility (QA §4, byte-for-byte from
   the backup DB) holds; on full DB rebuilds, multi-member canonical groups are now
   order-sensitive where pre-NEAR-2 they were bucket-deterministic. Narrow, owner-chosen
   consequence of first-owner-wins — record it in the final addendum rather than change it.
6. **[observation] Provenance drift in the rare recovery path.** The crash-window branch
   attributes the owner sha's claim to the *claiming variant's* dataset/category (line 2786).
   Factually it is then the first writer of that claim row, so defensible; single-process
   + run lock (L-8) makes the window tiny. Live DB shows zero dangling owners today.
7. **[observation] Doc coherence gaps (cheap, folded into the gate below).** The R-16
   bounded-growth note (gemma_dataset_harvester.py:2236-2238) enumerates what "can still grow"
   and now omits `canonical_owner` (one row per distinct canonical key, same growth class
   as content_index). COMPLETION_SUBPLAN.md line 414 still states the literal "meter reports 0
   cross-split pairs" acceptance the owner re-scoped away (contradicts its own NEAR-2 note at
   lines 388-391). The NEAR-1 report revision reads "NEAR-2 … DONE 2026-11-30" written
   pre-gate. The r13 test name (test_migration_v4_to_v5_creates_cache_table) now asserts
   SCHEMA_VERSION == 6 — cosmetic staleness only.
8. **[observation] Craft is good.** `_canonical_content_key` is pure, documented honestly
   (token/fallback path asymmetry disclosed and pinned by test; docstrings-vs-comments
   distinction stated correctly), naming mirrors the lookup_/claim_ pair, skip-token set is
   justified inline, CRLF/blank-line/comment equality and string/token-difference negativity
   are all directly tested. `rec["full_code"]` is safe: corpus membership requires a
   non-empty str full_code (_record_content_sha, line 2315-2320). tokenize/io/re/hashlib
   already imported. No dead code; no swallowed exception beyond the documented fallback.
9. **[observation] Falsification credibility.** 17F/0P at base is consistent with the suite:
   every compaction test ends on a canonical-owner assertion or a canonical_owner SQL select,
   so the base fails on missing mechanism, not on incidental asserts.

## 3. Required changes

REQUIRED-CHANGES:

1. **Add the scar-state regression test** (defect-class negative case): a fresh DB where BOTH
   exact shas are pre-claimed in `content_index` with OPPOSITE splits and
   `canonical_owner` is empty, with the owner record staged first; compact once; assert
   (a) both records materialize in exactly one split, (b) that split equals the FIRST-SEEN
   record's claim, (c) the moved record's own stale claim still exists but was not consulted,
   (d) count preserved, (e) second compaction is a byte-stable no-op. Mirror it with the
   variant-staged-first ordering (pins the first-seen precedence explicitly instead of leaving
   it implicit).
2. **Add the crash-window convergence test**: pre-seed claim_canonical_owner(K, O_sha) with
   NO content_index claim for O_sha, stage only variant V (same K, different exact sha);
   compact; assert lookup_content(O_sha) is now present while lookup_content(V_sha) is ABSENT
   (pins that the claim is made at the OWNER sha — kills the own-sha mutant); then add O to
   staging, re-compact, and assert O and V share one split and the owner row is unchanged.
3. **Commit-gate directives (documented, non-blocking for iteration 2 code):**
   (a) COMPLETION_SUBPLAN.md line 414 — reword the decision-table acceptance to the re-scoped
   canonical-class criterion (0 same-canonical-key cross-split pairs; 60 residual to NEAR-3)
   so the committed plan cannot outlive the contradiction; (b)
   qa_qc/reports/NEAR-1_corpus_measurement.md — the "DONE 2026-11-30" entry must match the
   actual gate outcome at commit time; (c) gemma_dataset_harvester.py:2236-2238 — add
   canonical_owner to the enumerated unbounded growth rows. (a) is the orchestrator's file:
   the orchestrator, not the coder, applies it — this is a gate condition on the commit, not
   a coder fence violation.

## 4. Suggestions (non-blocking)

- Add a formal cross-category canonical test (audit-verified working here; the four QA
  category passes will exercise it for real — cheap insurance before they run).
- Consider asserting, in one compaction test, that the rebuilt content_category rows carry
  each record's OWN sha (the presence-unchanged claim currently rests on diff-reading only).
- For NEAR-3: state the acceptance universe (meter-candidate pairs vs full enumeration), and
  consider seeding the LSH ownership index from canonical_owner so approximate ownership
  inherits canonical first-seen precedence rather than competing with it.
- If a manifest-semantics touch happens later: one sentence that train_rows/eval_rows count
  staged split LABELS, which canonical routing can re-home at compaction.

## 5. Bottom line

Implementation and measurements are honest and reproduce exactly (69 to 60, 9 to 0 in every
reading, counts/bytes/stability confirmed first-hand). The rejection is purely the
invariant-pinning gap: the two states that made this defect real — conflicting legacy claims
and the claim-window partial state — have zero regression coverage, and both admit plausible
mutants that keep the suite green. Add the two tests above; nothing in the mechanism itself
needs to change.
