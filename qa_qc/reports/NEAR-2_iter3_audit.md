# NEAR-2 iteration 3 - AUDITOR report (Python 3.11 CI fix)

Repo: `O:\Data\Programming\Github\Dataset Harvester`. Falsification base: `002177d` (the committed
iteration-2 state). Interpreters: 3.14.6 (repo default), 3.11.18 (`%TEMP%\venv311`).
Inputs: coder/QA iteration-3 sections (appended to the iter1 report files), full module/test
diffs, and first-hand dual-interpreter verification (below).

TASK: NEAR-2 (iteration 3)
VERDICT: APPROVE

---

## 1. Independent verification (auditor, first-hand)

| Check | Result |
|---|---|
| 3.14 battery | **662 passed, 1 skipped** - reproduced |
| 3.11.18 battery | **661 passed, 2 skipped** - reproduced (extra skip = the pre-existing r15 3.12+-gated test; its reason text already names the f-string tokenizer asymmetry) |
| Falsification at `002177d`, 3.11, iteration-3 test file | **2 failed / 18 passed** - reproduced; the two failures are exactly `test_canonical_key_non_python_prose_fallback_stable` + `test_canonical_key_prose_fallback_and_valid_python_token_path`. RIGHT signature for a fix of this class: the tests pinning the changed contract fail at base, everything else passes - the new test fails FOR THE BUG, not for a missing helper |
| Corpus-key invariance (my fingerprints over all 13,657 records) | fixed vs base per interpreter: **3.14 identical** (764f6666..., 13,636 groups), **3.11 identical** (a303d4ea..., 13,631 groups) - direct proof no AST-valid corpus record emits a non-whitespace ERRORTOKEN on either interpreter, so the rule cannot misroute valid Python at corpus scale |
| 3.11 fallback signal shape | the fixture prose streams (no raise) with NON-WHITESPACE ERRORTOKENs ('?', quote) - the exact condition the rule checks; prose key = whitespace-collapse hash on BOTH interpreters |
| Whitespace-only ERRORTOKEN | 3.11 emits ERRORTOKEN('\xa0') for stray NBSP; `tok.string.strip()` exempts it - correct (protects valid-adjacent layout, e.g. form feeds, from misrouting) |
| Live state | DB user_version=6, 13,636 owners; train 90B6BDA1... / eval 9ECF2A59... byte-identical to iteration 2; meter records 13,657, cross_split_pairs **60** |
| Scope | module diff = exactly 4 hunks (module docstring, version-comment history, version constant, key helper); r6:434 + r16:1076 moved live5->live6; no other test changed; no 0.9.0-live5 pin remains; working tree = the 6 declared files |

## 2. Findings

FINDINGS:

1. **[material -> closed] The fix is correct and minimal.** A non-whitespace ERRORTOKEN routes
   to the same whitespace-collapse fallback as the exception path; whitespace-only ERRORTOKENs
   are ignored; the token list is built in the loop instead of a comprehension - functionally
   equivalent otherwise. The dual-interpreter fingerprint equality (base == fixed on both)
   empirically proves the "valid Python never emits one" premise at corpus scale, and both
   batteries plus the exact falsification close the CI red.
2. **[material] QA's I3.7 impact claim is wrong in its second half; the module docstring's
   sentence is false - doc corrections required (gate below).** My measurements: (a) the
   253-record cross-interpreter divergence count reproduces exactly (247+ visible f-string
   syntax in my scan; PEP 701 is the cause - 3.12+ splits f-strings into FSTRING_* runs, 3.11
   keeps one STRING token); (b) "all 253 are canonical singletons" is TRUE on 3.14 (0
   straddling groups, re-verified), but "0 straddling on both views" is FALSE: under the 3.11
   key view there is ONE 13-MEMBER STRADDLING GROUP - the empty-token-stream key e3b0c442...
   (= sha256 of the empty join). On 3.11, comment-only text with CR line endings tokenizes to
   pure COMMENT/NL noise -> skipped -> an EMPTY token stream -> the same digest as the
   whitespace-collapse fallback of empty text; 5 dipesh/python-code-ds-mini records
   (comment- and CR-heavy; 4 train + 1 eval) that 3.14 keys distinctly all collapse into the
   existing 8-member empty group. Consequences precisely: NOT a missed leak (the straddling
   members are genuinely different programs - different comment bodies; a FALSE-MERGE artifact
   of 3.11's coarser tokenizer); on the supported runtime (3.14) the committed state satisfies
   0 straddling; the concrete hazard is a 3.11 compaction over the same staging+DB re-homing
   1 eval record to train (and back on interpreter return) - bounded, leak-free,
   self-limiting, but real split instability across interpreters. The
   `_canonical_content_key` docstring "corpus keys are identical across interpreters and
   unchanged by this check": the second clause is true (my fingerprints), the first is false
   for the 253.
3. **[observation] Empty-key aliasing is a latent design wart, not a live defect.** The token
   path of a comment-only program and the fallback path of a whitespace-only string both hash
   `"".encode()` - the iteration-1 QA boundary claim "fallback key space is disjoint from
   token key space" is false at the empty string, on 3.14 too (8 comment-only records already
   share the key there). Benign today (unifying near-empty programs is conservative; 3.14
   straddling stays 0) but it is the amplifier that turns 3.11's CR leniency into the one
   straddling group. Fix, if ever wanted: path-tag the hash input (token vs fallback) - which
   re-keys the live owners table, so it belongs in NEAR-3's design, not a new NEAR-2
   iteration.
4. **[observation] Adjudication of the re-audit question (iteration 4 or doc?): DOCUMENT, do
   not iterate.** Interpreter-stable keying would require normalizing PEP 701 f-string token
   runs and 3.11 CR handling - re-keying the shipped 13,636-row owners table for a guarantee
   no supported flow needs: the pipeline runs on the owner's 3.14; CI never runs the pipeline;
   the state DB is environment-local; the manifest records the version. The guarantee that
   matters - "0 same-canonical-key cross-split pairs under the key the running interpreter
   computes at compaction time" - holds on 3.14 for the committed state (audit-verified
   twice), and a 3.11-native fresh run unifies its own partitions and is leak-free under its
   own notion. The residual (cross-interpreter DB portability, quantified: 253 records re-key
   on 3.11, one eval record re-homes) is a documented limitation, not a defect. NEAR-3 should
   make the same call explicitly.
5. **[observation] The new test is non-vacuous, cross-version, and contract-level.** It pins:
   the formula-computed fallback key (no fixture-hardcoded digests), both prose variants, the
   one-of-two-shapes fallback SIGNAL itself (raise OR non-whitespace ERRORTOKEN - a
   version-agnostic assertion that would also catch a future stdlib tokenizer change silently
   skipping the fallback), and the negative case (valid code must NOT take the fallback; its
   variants still share the token-path key). It fails at base exactly on the interpreter
   where the bug lived. Robust as the iteration-2 pins were.
6. **[observation] Version/pin/comment discipline matches the cycle convention:** live5->live6
   with the narrative in the HARVESTER_VERSION comment block, r6+r16 literals moved together,
   module docstring updated, schema untouched (v6). Reports again rode as appended sections in
   the iter1 files (same hygiene nit as iteration 2).

## 3. Commit-gate directives (doc-only, unambiguous; ride the iteration-3 commit)

REQUIRED (commit-gate, docs only):

1. `gemma_dataset_harvester.py`, `_canonical_content_key` docstring: replace "so corpus keys
   are identical across interpreters and unchanged by this check" with wording that keeps the
   true clause and drops the false one, e.g.: "the check changes no corpus key on any
   interpreter (verified: full-corpus fingerprints identical base-to-fix on 3.11 and 3.14).
   NOTE: the token stream itself is CPython-version dependent (PEP 701 f-strings; 3.11 CR
   leniency) - ~1.85% of live-corpus records key differently on 3.11 vs 3.12+; the canonical
   key is supported PER-INTERPRETER and the state DB + staging tree are treated as
   environment-local (production runtime: 3.14)."
2. `qa_qc/reports/NEAR-2_iter1_qa.md` I3.7: correct the impact statement to match measurement:
   253 divergences confirmed (reproduced); "all singletons, 0 straddling both views" -> "all
   253 singletons and 0 straddling on 3.14 (supported runtime); under the 3.11 key view the
   empty-token-stream key e3b0c442 forms one 13-member straddling group (4 train + 1 eval
   comment/CR-heavy dipesh records false-merged with the 8 empty-key records); a 3.11
   compaction over the same DB would re-home 1 record; false-merge artifact, not a missed
   leak, not a 3.14-state defect."
3. Cycle log DONE row: mention the iteration-3 interpreter-stability fix, the live6 bump, and
   the per-interpreter keying limitation as a carried note for NEAR-3.

## 4. Suggestions

- NEAR-3 brief: path-tagged key hashing (fixes the empty-key aliasing), acceptance-universe
  wording (meter candidates vs full enumeration), LSH precedence seeded from canonical_owner,
  and an explicit stance on interpreter portability of the state DB.
- If CI ever runs corpus-integrity checks (it currently does not), mark them 3.14-only; the
  253-record divergence is exactly why such a check must name its runtime.
- Final addendum: canonical-group count at the supported interpreter is 13,636 (matches the
  owners table exactly); the 3.11 count (13,631) should not appear without its interpreter.

## 5. Bottom line

The iteration-3 fix is correct, corpus-invariant on both interpreters (first-hand
fingerprints), pinned by a contract-level cross-version test with the right falsification
signature (2F/18P, failing FOR the bug), scope-clean, and both batteries green on 3.11 and
3.14. The escalated divergence is real but runtime-neutral for the supported product; the
overreach is in one docstring sentence and one QA impact clause, both fixed by the doc-only
gate above. Iteration 4 for interpreter-stable keys would be over-engineering: rejected
deliberately, documented instead.

APPROVE - commit with the three gate items; NEAR-2 (iteration 3) is DONE.