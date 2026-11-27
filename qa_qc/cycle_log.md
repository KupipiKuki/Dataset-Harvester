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

## R-4 — content-hash split ownership + dedup — DONE 2026-11-27
- iterations: 2 (qaqc fails: 1 — F-1 cross-category dedup gap; auditor rejects: 0)
- files: `gemma_dataset_harvester.py` (+188/−3: content-only split key in is_eval_holdout; `content_index` table = global split owner, INSERT OR IGNORE, ratio-change-stable; `content_category` presence ledger PK(sha,category) with lookup/claim; unified row-loop dedup before freshness — quarantine never claims; counters `duplicates_skipped`/`cross_category_duplicates`; idempotent backfill at DB open), `tests/test_remediation_r4.py` (new, 18 tests incl. h2/h3/h4 F-1 regressions + backfill), `tests/test_remediation_r3.py` (one assertion split-agnostic — ratified: real bucket migration 0.398→0.134 across ratio 0.25, worktree-replayed green on both modules, falsified)
- probes retired: P8 (7/13 remained at approval: P2a, P2b, P3, P5×3, P7)
- evidence: `qa_qc/reports/R-4_iter1_qa.md` (FAIL, F-1 + Item-D ratification), `R-4_iter2_qa.md` (PASS; `R-4_iter2_verify.py` 17 adversarial checks incl. drift bound, race sim, backfill idempotence); auditor APPROVE (10 observations, 0 material)
- rulings: cross-category policy = write-with-owner-split (correct product call); records_saved = "present in corpus" RATIFIED; all-dup dataset → YIELD_EXHAUSTED path acceptable interim (dup-aware status routed to R-5/R-9); defensive race branch accepted as L-8 scope but should be pinned (R-15); MinHash near-dup deferral sound (C-4 remainder on record)
- auditor suggestions carried forward:
  - **R-2 (BINDING):** claim↔write atomicity (stage-then-claim or single transaction) + migration reconciliation: purge iter-1/backfill duplicate lines from existing jsonl trees AND detect/repair phantom presence rows (claim without physical record) — else today's I/O-failure scar propagates permanently into compacted outputs. Fallback if R-2 slips: ~6-line presence-rollback on write exception.
  - R-2/R-5: fold `PRAGMA user_version` gating onto the every-open backfill as part of R-2's migration bump.
  - R-5: dup-aware status (HARVESTED_DUP_ONLY or `duplicates_skipped>0 && records_saved==0` distinct path); interleaved-error streak decision (R-3 handoff still open); consolidate write-only `attempts` double-encoding; update taxonomy doc-block (HARVESTED "records saved > 0" wording + dup-only cause of HARVESTED_EMPTY).
  - R-15: regression test for the defensive claim-race branch; pin cross_category_duplicates==1 across sha bumps.
  - R-9: per-dataset/per-status counters (dup-only + schema-invalid invisible per dataset today); includes HARVESTED_DUP_ONLY naming.
  - final addendum: record ratified records_saved semantic + C-4 closure statement (exact-dup + straddle closed; MinHash deferred as optional).
  - craft (opportunistic): production NOTE comment at ~:517 references "QAQC iter-1" — de-process the prose; per-record double-commit is an R-5+ batch-transaction candidate.

## R-2 — versioned staging + compaction — DONE 2026-11-27 · P0 BAND CLOSED
- iterations: 2 (qaqc fails: 1 — F-1 non-injective staging stems → cross-dataset purge → silent permanent corpus loss; auditor rejects: 0)
- files: `gemma_dataset_harvester.py` (+705/−207 cumulative: per-(dataset,sha) staging under `staging/` + `staging/quarantine/`; injective `_staging_stem` (sanitized__sha256[:10]) at exactly 4 sites; `_atomic_write_jsonl` temp+fsync+os.replace; `_compact_category` at category start+end rebuilds train/eval/quarantine.jsonl from staging (dedup authority; split sides exclusively from content_index); purge order = durable write → purge superseded → record_result; self-presence rewrite (records_saved idempotent); `content_category` rebuilt as derived cache every compaction (phantom rows structurally repaired; content_index never rebuilt); stage-then-claim; legacy append-era migration one-shot via harvest_meta, crash-resume idempotent, content-hash dedup; PRAGMA user_version=2 gates R-4 backfill; orphan re-home policy (rename/merge, target authoritative); records stamped `sha`+`harvested_at` everywhere), `tests/test_remediation_r2.py` (new, 22 tests), `tests/test_remediation_r4.py` (2 hunks E-1/E-2 — ratified: old expectations contradicted the binding handoff)
- probes retired: P7 (**6/13 remain: P2a, P2b → R-10; P3 → R-7; P5×3 → R-5**)
- evidence: `qa_qc/reports/R-2_iter1_qa.md` (FAIL, F-1 + collision/edges repro scripts), `R-2_iter2_qa.md` (PASS; three-way prefix collisions, 12 unicode/adversarial ids, glob-anchoring proof, orphan no-resurrection, renames audit); auditor APPROVE (10 observations, 0 material) + BAND-CLOSURE ruling
- key rulings: purge-on-zero-yield = correct revise-to-latest semantic (transient anomalies structurally fenced: purge only after completed row loop; pre-row-loop failures never purge); orphan re-home ratified (both external-corruption-only edges accepted, self-extinguishing); counter pair RATIFIED: `train_rows`/`eval_rows` = new rows staged this run, `records_saved` = present-in-corpus; race-branch removal moots R-4 suggestion-5; claimless legacy content claimed at current ratio = acceptable one-time transition; compaction O(corpus)×2 fine at scale → R-14/R-16 acceptance notes
- BAND CLOSURE (auditor, verbatim essence): C-1..C-4 closed at invariant level; P0-class residue scan: none unmanaged — every residual is a documented policy decision with an owner task or a state the writer cannot produce; P1 primitives clean, nothing cornered (attempts/statuses→R-5, quarantine staging→R-6 work-queue, content_index/content_category stable under compaction→R-13, harvest_meta+user_version→migration story, counters→R-9)
- auditor suggestions carried forward:
  - R-9: per-dataset manifest visibility for (a) version-bump-purged-to-zero datasets, (b) dup-only datasets, (c) unattributable/torn staging files; corpus-retains-last-good-version semantics under EXHAUSTED/REJECTED/SCHEMA_INVALID must be manifest-visible; consider operator flag `purge_on_empty_harvest` (with R-14/R-16).
  - R-5: dead-letters must never purge staging (structure already guarantees — keep it); refresh status-taxonomy doc-block (HARVESTED_EMPTY now also = all-duplicate + version-bumped-to-zero; records_saved semantics); adopt or drop `claim_category_occurrence`'s now-unused bool return; dup-aware status; interleaved-error streak decision (still open from R-3).
  - R-6: quarantine staging per (dataset,sha) is the ready-made revision work-queue; reintegration = fresh-write path into corpus staging (verify no extra bookkeeping first); optional `.corrupt` quarantining of unparseable staging in its hygiene pass.
  - R-14/R-16: compaction cost + staging rotation/`.tmp` sweep as acceptance notes.
  - final addendum: records_saved/train_rows/eval_rows semantic pair; race-branch moot; legacy one-time split reshuffle; pre-fix mixed-version attribution limit; mixed-source/torn-file orphan edges (external-corruption-only).
  - craft: convert the two process-prose NOTE comments (~:493, ~:1271) to plain engineering notes at next touch.

## R-5 — retry/backoff state machine — DONE 2026-11-27
- iterations: 2 (qaqc fails: 0; auditor rejects: 1 — documentation truthfulness only; all logic/tests approved as delivered at iter 1)
- files: `gemma_dataset_harvester.py` (state-machine rewrite: `next_eligible_at` + SCHEMA_VERSION 2→3 migration, needs_harvest/record_result rewritten, constants MAX_ERROR_ATTEMPTS=5 / base 6h / cap 24h, short error codes ≤64 with detail→schema_json.error_detail ≤500, `HARVESTED_DUP_ONLY` + claim-bool adoption, taxonomy doc-block rewritten; iter-2: family-scoped retention statement + truthful backfill comment), `tests/test_remediation_r5.py` (new, 33), `tests/test_remediation_r3.py` (3 ratified adaptations — old retry-forever pins), `tests/test_remediation_r4.py` (1 ratified adaptation — HARVESTED_EMPTY→HARVESTED_DUP_ONLY per R-4 addendum), `REMEDIATION_PLAN.md` (orchestrator amendments per auditor directive)
- probes retired: P5×3 (**3/13 remain: P2a, P2b → R-10; P3 → R-7**)
- state machine (ratified): transient errors (GEMMA/LOAD_ERROR) → exponential backoff 6h/12h/24h/24h → ERROR_EXHAUSTED at 5; EMPTY_DATASET version-stable (no timer); zero-yield family (HARVESTED_EMPTY/SCHEMA_INVALID) count-cap 3 → YIELD_EXHAUSTED, no timer (SCHEMA_INVALID no-timer = accepted plan deviation, determinism rationale + fenced-suite what-if evidence — plan §3 R-5 AMENDED); ONE shared consecutive-failure streak, stricter cap wins, latest recording's family picks terminal; ANY (sha,last_modified) change re-enables everything; corrupt next_eligible_at fails open once; DELETE-row operator recovery documented+proven
- evidence: `qa_qc/reports/R-5_iter1_qa.md` (PASS, 41-check state-machine script, what-if build proving the SCHEMA_INVALID timer conflict), `R-5_iter2_qa.md` (PASS, comment-only scope + k3-matching wording); auditor REJECT(iter1: false unconditional retention guarantee + false backfill "no-op" claim — both material because the doc-block is the canonical contract R-9/R-16 transcribe) → APPROVE(iter2, both RCs discharged, plan amendments faithful)
- auditor suggestions carried forward:
  - R-9: explicit position on HARVESTED_DUP_ONLY in datasets_harvested + per-status meaning of records_saved (=0 on failure recordings despite live corpus, pre-existing); build counters only AFTER R-8 adds LICENSE_BLOCKED (status set final); expect doc-block family lists to gain one terminal entry.
  - R-6: reintegration (fresh-write→HARVESTED) resets the shared streak — self-heals pre-landing HARVESTED_EMPTY attempts; no separate attempt bookkeeping (already added to plan §3 R-6).
  - R-11: wire the three backoff constants + license policy as config keys, cite in taxonomy block when they move.
  - R-14/R-16: batch per-record commits (claim_content/claim_category_occurrence) into per-dataset transactions; DELETE-row recovery text = seed for R-16 CLI flag.
  - record: do NOT retroactively rewrite QA artifacts (R-5_iter1_verify.py d0 check quoting the old sentence stays as iteration-1 counterexample evidence).
  - R-5 sequencing note: `_KNOWN_STATUS_CODES`/`TERMINAL_STATUSES` are the clean extension points for R-8's LICENSE_BLOCKED.

## R-7 — AST-based freshness detection — DONE 2026-11-27
- iterations: 1 (qaqc fails: 0, auditor rejects: 0)
- files: `gemma_dataset_harvester.py` (check_freshness replaced: `DEPRECATED_SYMBOLS` frozenset single source of truth — passed by identity to audit_python_record, pattern-derived for the built-in AST walker (`_python_deprecation_reasons`: Attribute/Name-qualifier {np,numpy} + attr-equality, .iteritems Calls); `"append"` removed with 4-method verification-attempt documented; `FRESHNESS_STRATEGIES`/`FRESHNESS_STRATEGY_REGISTRY` R-11 seam, zero config reads; signature unchanged; non-string full_code str-coerced), `tests/test_remediation_r7.py` (new, 40 tests)
- probes retired: P3 (**2/13 remain: P2a, P2b → R-10**)
- evidence: `qa_qc/reports/R-7_iter1_qa.md` (+ verify script: 14 near-miss passes, 15 genuine syntactic positions quarantined, symbol identity proven by constant-mutation, falsification 22-fail/18-genuine-hold analyzed per-test); auditor APPROVE (9 observations, 0 material)
- rulings: frozenset loud-fail KEPT (external mutation = contract violation → loud category abort preferred over silent hedging; contract assertion bound to R-15/R-16); blind spots (aliased qualifier, getattr, bare-Name import, shadowed-local-np) parity-neutral — all equally missed pre-fix, documented, deeper analysis is the external package's charter; module-docstring "AST-based" overclaim = observation (unverified delegation, not pinned-test contradiction like R-5's rejection) with directive to qualify "in the built-in path" at next touch; parse-reuse declination RATIFIED (different texts; helper-kwarg extension point noted); R-11 seam = right foundation (mapping override fits plan exactly); R-6 coherence clean (codemod output passes this checker; revised code = new sha → normal claim path)
- HARNESS RECORD (auditor finding 9, per lead investigation): user roster swap landed mid-R-7 — provider `alibaba-token-plan` → `opencode-go`; coder `glm-5.3#high`→`glm-5.3`; qaqc `deepseek-v4.1-flash-1017#high`→`minimax-m3.1-flash`; auditor `deepseek-v4-pro-0813#max`→`deepseek-v4.1-flash` (review-depth de-escalation recorded for judgment-continuity transparency; this audit was evidence-consistent either way). Committed SEPARATELY from R-7 (config commit); skill roster table synced by orchestrator; three-family independence preserved (GLM/MiniMax/DeepSeek).
- auditor suggestions carried forward:
  - R-15/R-16 (BINDING): in a green-with-auditor environment assert (a) audit_python_record does not mutate deprecated_symbols, (b) module-docstring "AST-based" re-evaluated against the package's behavior and qualified "in the built-in path" if needed; (c) add crafted non-string full_code test + shadowed-np doc line.
  - R-11: adopt or explicitly reject per-call `set(DEPRECATED_SYMBOLS)` copy at seam wiring; keep the content-equality pin either way.

## R-8 — license capture + allowlist gate — DONE 2026-11-27
- iterations: 1 (qaqc fails: 0, auditor rejects: 0)
- files: `gemma_dataset_harvester.py` (`_list_datasets_enriched` expand=["cardData","gated","lastModified","sha"] + TypeError fallback; license extraction/normalization/fnmatch matching incl. multi-license all-parts-must-pass; gate after needs_harvest BEFORE stream/LLM; LICENSE_BLOCKED → TERMINAL_STATUSES (version-stable, no streak consumption, never purges); SCHEMA_VERSION 3→4 + license column; license threaded through all record sites; taxonomy doc-block updated), `categories.yaml` (license_allowlist + license_missing_policy with disclosed cc-by* breadth), `tests/test_remediation_r8.py` (new, 64), `tests/test_remediation_r5.py` (one ratified line: SCHEMA_VERSION ==3 → >=3)
- probes: none mapped (H-4 was a compliance gap) — tally steady 2/13
- evidence: `qa_qc/reports/R-8_iter1_qa.md` (+ verify script 24/24: 0-LLM/0-loader block proof, 18-case matching matrix, real v3→v4 migration, live-hub cardData confirmation; falsification 64/64 pre-fix); auditor APPROVE (9 observations, 0 material)
- rulings: **manifest clause met-by-amendment** (persistence+exposure done now; "manifest lists license per harvested dataset" carried to R-9 acceptance per plan brief — R-5 precedent); cardData deviation from task-row literal ratified (live 400 on expand=["license"]); LICENSE_BLOCKED streak-reset ratified (sole-exception argument rejected; version-terminal bounds any loop); fail-open allowlist edges acceptable until R-9 validator; stale-block recovery via documented DELETE-row procedure
- **OWNER DECISION PENDING (auditor finding 3):** default allowlist `cc-by*` matches NC variants (cc-by-nc-4.0 passes default gate). Auditor recommendation: keep disclosed default only for non-commercial/research corpora; for commercial training use narrow to explicit `cc-by`, `cc-by-3.0`, `cc-by-4.0` (+`cc-by-sa*` if share-alike acceptable). One-line yaml edit. **Record owner's ratification/narrowing here BEFORE first live harvest.**
- auditor suggestions carried forward:
  - R-9 (explicit acceptance): manifest lists license per harvested dataset AND LICENSE_BLOCKED rows (policy auditability); validator must reject explicitly-empty license_allowlist loudly (no silent permissive default); weigh per-record license stamping at staging write; explicit position on HARVESTED_DUP_ONLY in datasets_harvested; per-status records_saved meaning documented.
  - R-11: reconcile module license constants with config wiring (no duplication); wire backoff constants per plan.
  - R-12: broaden expand fallback beyond TypeError during discovery-error rework; TRUNCATED as schema_json/column signal, NOT a 12th status (taxonomy frozen post-R-9 — auditor directive).
  - R-16: pin hub floor (or test 0.x with TypeError path); CLI-ify DELETE-row recovery for LICENSE_BLOCKED/YIELD_EXHAUSTED/ERROR_EXHAUSTED; optional one-off license backfill for pre-R-8 NULL rows; operator-doc line: widening allowlist + DELETE-row recovers stale blocks.
  - taxonomy note (auditor finding 8): 11 statuses today — 6 terminal (HARVESTED, HARVESTED_DUP_ONLY, REJECTED_BY_GEMMA, LICENSE_BLOCKED, YIELD_EXHAUSTED, ERROR_EXHAUSTED), EMPTY_DATASET version-stable, 2 count-capped, 2 backoff. R-9 may build on this as the final set.
