# Remediation Implementation Plan — P1/P2/P3 Bands

Prepared by the remediation cycle orchestrator, 2026-11-27, after P0 band closure.
This is the **tactical execution plan** for the remaining backlog. Companion documents:

| Document | Role |
|---|---|
| `AUDIT_REPORT.md` §3/§5/§6 | Backlog of record: findings, optimizations, task rows + acceptance criteria |
| `qa_qc/cycle_log.md` | Ledger of record: per-task entries, verdicts, rulings, ALL carried-forward suggestions (this plan folds them into per-task briefs) |
| `.opencode/skills/remediation-cycle/SKILL.md` | Canonical cycle protocol (spawn templates, iteration caps, bookkeeping, safety rails) |
| `qa_qc/reports/` | QAQC evidence (verify/collision/edge scripts are reusable regression harnesses) |

**How to use:** each coder spawn for task R-n should quote the task row from `AUDIT_REPORT.md` §6 verbatim AND the corresponding brief below (§3). The briefs are binding addenda: items marked **[carried]** come from auditor rulings in the cycle log and are acceptance-level for the task.

---

## 1. State snapshot (post-P0, commit `9dd7bb2`)

- Commits: `0a9b8c6` baseline → `e606b43` R-1 → `1831c91` R-3 → `2927d05` R-4 → `9dd7bb2` R-2 (all audited).
- Tests: **73 passing** (3 original + 17 R-1 + 13 R-3 + 18 R-4 + 22 R-2). pyflakes clean.
- Probes: **6/13 confirmed** — P2a/P2b (→R-10), P3 (→R-7), P5×3 (→R-5). Retired: P1a/P1b/P1c/P4 (R-1), P6 (R-3), P7 (R-2), P8 (R-4).
- Criticals C-1…C-4 closed at invariant level (auditor band-closure ruling in cycle log).
- Architecture now: strict LLM-output choke point (`parse_schema_map`) → provenance-independent harvest-site validation → per-(dataset,sha) atomic staging (corpus + quarantine classes) → compaction into `train/eval/quarantine.jsonl` → `content_index` (immutable split owner) + `content_category` (derived presence cache, rebuilt per compaction) → status taxonomy with `attempts`-capped zero-yield re-eligibility → `harvest_meta` KV + `PRAGMA user_version` (currently 2) migration story.
- Repo hygiene: git initialized (R-16 partially pre-delivered: `git init`, `.gitignore`, per-task audited commits).

## 2. Execution order and dependencies

```
P1:  R-5 (backoff/status matrix)
     └─→ R-7 (AST freshness)  ─┐
     └─→ R-8 (licensing)       ├─→ R-9 (hardening/observability) ─→ R-6 (revision stage, 3dd feature capstone)
                               │
P2:  R-10 (slicer) ✅  R-12 (discovery/streaming) ✅  R-13 (schema cache) ✅  R-11 (config) ✅   [quick wins landed]
     R-11 (config wiring — AFTER R-7: verifier selects freshness strategy) ✅ 2026-11-28, 3 iterations
     R-15 (test expansion — AFTER R-5/R-7 so it pins final semantics)
     R-14 (parallelism — LAST in P2: riskiest, benefits from R-13 + R-15)
P3:  R-16 (repo/CI/ops baseline) ─→ A-1 (audit closure addendum, orchestrator-owned)
```

Rationale: R-5 first so the status matrix is stable before R-8 adds `LICENSE_BLOCKED` and R-9 builds counters/manifest over the final status set. R-7 before R-6 because the revision stage must re-audit with the new AST-based checker. R-6 last in P1 (largest feature, builds on quarantine-staging work queue). Effort remaining ≈ 14 dd (P1: 7, P2: 5.5, P3: 1.5).

Probe end-state: after R-5, R-7, R-10 the tally reaches **0/13 confirmed** — **ACHIEVED 2026-11-27 (R-10 audited; probe file unmodified).** `probe_findings.py` then inverts purpose — see R-16 brief for sentinel conversion (its exit code is 0 only while ALL defects reproduce; never gate CI on it as-is).

---

## 3. Per-task implementation briefs

### R-5 — Retry/backoff state machine (P1, ~1 dd) — retires P5×3
Row: attempts/next_eligible_at columns; exponential backoff; dead-letter after N; EMPTY_DATASET stable-until-sha-change; short error codes in status. Fixes H-1b, M-6.
- `attempts` column already exists (R-3). Add `next_eligible_at`; bump `SCHEMA_VERSION` 2→3 via the established `user_version` migration path.
- Extend attempt increments to error statuses (`GEMMA_ERROR`, `LOAD_ERROR`, `EMPTY_DATASET`, `SCHEMA_INVALID`) with exponential backoff (`next_eligible_at = now + base·2^attempts`, cap); dead-letter status after N (reuse `YIELD_EXHAUSTED` pattern or new `ERROR_EXHAUSTED` — coder's call, auditor rules). `EMPTY_DATASET` stable-until-sha-change.
  - **AMENDED 2026-11-27 (R-5 audit, accepted deviation):** `SCHEMA_INVALID` belongs to the count-capped zero-yield family WITHOUT a time timer — it is deterministic given (version, LLM output), so a delay adds nothing; the shared 3-attempt cap bounds total attempts, satisfying H-1b's "attempted ≤ N". Evidence: a plan-literal timer breaks 5 tests including byte-identical fenced `tests/test_remediation_r1.py` (what-if build: `qa_qc/reports/R-5_iter1_qa.md` references). Dead-letter name chosen: `ERROR_EXHAUSTED` (transient family, N=5, base 6h / cap 24h); `YIELD_EXHAUSTED` (zero-yield family, N=3); ONE shared consecutive-failure streak, stricter cap wins, latest recording's family picks the terminal.
- **[carried R-1]** include `SCHEMA_INVALID` in the needs_harvest × status matrix.
- **[carried R-3]** explicit decision: zero-yield attempts vs interleaved error statuses — per-status counters vs global streak; make it a documented decision in acceptance, not an accident. Consolidate or comment the write-only `attempts` double-encoding (gating currently lives in `status`).
- **[carried R-4]** dup-aware status for all-duplicate datasets (`HARVESTED_DUP_ONLY` or distinct `duplicates_skipped>0 && records_saved==0` path) so healthy dup-only datasets don't wear `HARVESTED_EMPTY`→`YIELD_EXHAUSTED`; adopt or drop `claim_category_occurrence`'s unused bool return; consider batch transactions (per-record double-commit).
- **[carried R-2]** status-taxonomy doc-block refresh: `HARVESTED_EMPTY` now also means all-duplicate and version-bumped-to-zero(purged); document ratified `records_saved` = present-in-corpus; **dead-letters must never purge staging** (structure guarantees this today — pin with a test); document/CLI-ify `YIELD_EXHAUSTED` operator recovery (shared with R-16).
- M-6: `status` ≤64 chars, error detail to `schema_json`/separate column — no raw exception text in status (LOAD_ERROR:/GEMMA_ERROR: currently violate this).
- Fences: no staging/compaction changes (R-2), no probe edits; P5×3 retire naturally (needs_harvest must return False for backoff/dead-letter states — check the probe's confirm-condition: it asserts `needs_harvest=True` for unchanged-sha error statuses; backoff makes it False → INFO). Existing 73 tests green; P5-mirroring r3 tests (`test_error_statuses_retry_forever_with_unchanged_sha`) WILL legitimately need adaptation — flagged-deviation path (Item-D precedent: old expectation contradicts the new mandate).

### R-7 — AST-based freshness detection (P1, ~1 dd) — retires P3
Row: AST-based deprecation detection; reconcile fallback vs auditor symbol lists; remove `"append"` pending verification. Fixes H-3.
- Walk the parsed tree for `ast.Attribute`/`ast.Name`/`ast.Call` nodes (`np.bool`, `np.int`, `.iteritems()` calls) — strings/comments never false-positive. Reuse the parse from the raw-code-file slicing path where possible (avoid double-parse).
- Reconcile the two symbol lists: fallback tuple vs `deprecated_symbols` passed to `audit_python_record`; identical sets in both paths; `"append"` removed unless `dataset_freshness_auditor` semantics are verified (package not installed here — document the verification attempt; default = remove).
- Keep `check_freshness(record, category) -> (bool, reasons)` signature stable (consumed pre-staging-write in the row loop; r-tests pin quarantine-never-claims semantics).
- **[carried R-4]** note interplay: `verifier` config key (dead today) may select strategy — coordinate with R-11 so R-7 defines the strategy interface R-11 wires.
- Acceptance adds: `np.int64`, `list.append`, docstring-mentions never quarantined (probe P3 + own tests).

### R-8 — License capture & allowlist (P1, ~1 dd)
Row: license via `expand=["license"]`/`card_data` + `license_allowlist` config; license per dataset in state DB and manifest. Fixes H-4.
- Installed hub is 1.33.0: `list_datasets(..., expand=[...])` verified available; `DatasetInfo.card_data` exists. Live-probe confirmed `sha`/`gated`/`last_modified`(datetime) populated on default list calls.
- Skip disallowed licenses **pre-LLM** (saves stream-open + Gemma calls) with short status `LICENSE_BLOCKED` — must enter R-5's backoff matrix/doc-block (dependency: R-5 lands first).
- `categories.yaml`: add `license_allowlist` under `harvester:` (default permissive list e.g. mit/apache-2.0/bsd-*/cc-by*/cc0/public-domain/unlicense — auditor rules); missing license info → configurable policy (`allow`|`block`, default `allow` + manifest warning).
- State DB: `license` column (SCHEMA_VERSION bump 3→4 via user_version path). Manifest per-dataset license (manifest enrichment proper is R-9; store the data now).
- Fence: requirements.txt hub floor may need raising for `expand` — flag for R-16 pinning; don't pin here.

### R-9 — main() hardening + observability (P1, ~1 dd)
Row: explicit yaml-missing error, config schema validation, per-category try/except, incremental manifest. Fixes H-5.
- Manifest written incrementally (always reflects completed categories); per-category isolation (one failure doesn't abort the run); unknown `--category` fails before any work; missing PyYAML → clear RuntimeError.
- **[carried R-1/R-3/R-4/R-2]** summary counters + per-dataset manifest visibility: `schema_invalid`, `harvested_empty`, `yield_exhausted`, `duplicates_skipped` (currently category-level — make per-dataset visible), dup-only datasets, version-bump-purged-to-zero events (purge event in manifest), unattributable/torn staging file warnings; document corpus-retention semantics per status family in the manifest (NOTE: retention is family-scoped, not universal — pre-row-loop failures and ERROR_EXHAUSTED retain the previous version; the zero-yield family purges per ratified R-2 revise-to-latest policy; see R-5 taxonomy doc-block); consider operator flag `purge_on_empty_harvest` (auditor: only if corpus-loss pain reported — decision deferred here, document the option).
- Config validation: dataclass/dict-schema for `categories.yaml` (all keys `harvester.*` + per-category), clear errors naming the missing key. Dead keys `seq_len`/`verifier`: leave to R-11 (validation must not reject them yet).
- **[carried R-8 audit, EXPLICIT acceptance]** manifest lists license per harvested dataset AND LICENSE_BLOCKED rows (policy auditability); validator rejects an explicitly-empty `license_allowlist` loudly (no silent widening to permissive default); weigh per-record license stamping at staging write (self-describing corpus slices); take an explicit position on `HARVESTED_DUP_ONLY` in `datasets_harvested`; document per-status meaning of `records_saved` (=0 on failure recordings despite live corpus).
- **[carried R-8 audit, taxonomy freeze]** status set is final at 11 post-R-8/R-9 — build counters over it; R-12's TRUNCATED must NOT become a 12th status.
- Fence: `logging` migration is R-16 — R-9 may add counters/manifest fields but keep `print()` surface as-is.

### R-6 — Revision stage: quarantine → revise → reintegrate (P1, ~3 dd, feature capstone) — fixes H-2
Row: deterministic codemods (libcst) for quarantined records → re-audit → `revised.jsonl` with `revision_log`; wire `audit_and_revise` entry points if available.
- **[carried R-2, binding design note]** quarantine staging per (dataset, sha) is the ready-made work queue; reintegration = fresh-write path into corpus staging (then compaction materializes). **Verify no extra bookkeeping is needed** (presence claims, content_index split ownership for revised content — revised code is NEW content → new sha256 → normal claim path) before committing to the design; document findings either way.
- Deterministic codemods first: `iteritems→items`, `np.bool→bool`, `np.int→int`, `.has_key→in`, py2 print → py3 (scope list — auditor rules); libcst is a NEW DEPENDENCY → skill safety rail: flag for auditor approval in the cycle log; provide a pure-`ast`+regex fallback path if the auditor rejects the dep.
- Re-audit via R-7's AST checker (dependency); optional LLM modernization pass behind a config flag (reuse `_gemma_chat_completion` + `parse_schema_map`-style strict output contract — do NOT bypass R-1's choke-point discipline for any new LLM surface).
- Provenance: `revision_log` per record (rule applied, before/after hashes, timestamp); `revised.jsonl` materialized like other classes; drained counter in manifest (via R-9's counter surface).
- Optional hygiene **[carried R-2]**: `.corrupt` quarantining of unparseable staging files.
- **[carried R-5 audit]** brief note: successful reintegration (fresh-write → HARVESTED) resets the shared failure streak, so datasets sitting at HARVESTED_EMPTY attempts ≤2 when R-6 lands self-heal — do not add separate attempt bookkeeping for revised records.
- Acceptance (row): quarantined `iteritems`/`np.bool` records come back revised and pass `check_freshness`; quarantine behaves as a drained work queue.

### R-10 — AST slicer: decorators + async (P2, ~0.5 dd) — retires P2a/P2b → tally 0/13 — ✅ DONE 2026-11-27
Row: include decorator lines, support `ast.AsyncFunctionDef`; document top-level-only policy.
- Slice start = `min(decorator_list[0].lineno, node.lineno) - 1`; handle `ast.AsyncFunctionDef` identically; docstring-header logic must skip decorators correctly.
- Document top-level-only (no class methods / nested funcs) as explicit policy in the docstring.
- Probes P2a/P2b retire naturally; no probe edits.

### R-12 — Discovery & streaming robustness (P2, ~1 dd)
Row: log/count `list_datasets` exceptions; abort category loudly if all rank sources fail; re-open stream after LLM verdict; track `rows_scanned` + `TRUNCATED` flag. Fixes M-3/M-4/M-5.
- Discovery: capture exception type/message per rank source into summary (`discovery_errors`); all-three-failed → category-level error in manifest (R-9 surface) + no silent zero-candidate run.
- Streaming: close/discard the preview iterator before the LLM call; open a FRESH stream for bulk consumption after acceptance (fixes idle-connection stalls). Rows scanned vs saved tracked; cap-binding → `TRUNCATED` visible in state DB as a **schema_json/column signal, NOT a 12th status** (taxonomy frozen post-R-9 — R-8 auditor directive).
- **[carried R-8 audit]** broaden the `_list_datasets_enriched` fallback beyond `TypeError` (e.g. HTTP-400/BadRequest on expand) as part of the discovery-error rework — today a non-TypeError expand failure falls into the M-3 discovery-swallow class this task fixes.
- Fence: `print()`→`logging` is R-16; use summary counters for now.

### R-13 — Schema-map cache (P2, ~0.5 dd)
Row: cache keyed by column fingerprint; second run with identical columns → 0 LLM calls (manifest counter).
- Fingerprint ready-made: the sorted preview-column union already computed at the `ask_gemma_schema_map` call site (R-4 auditor verified). Key: `(dataset_id, fingerprint)` → validated schema map (canonical, all-literal — R-1 output is JSON-serializable by construction).
- **[carried R-1, binding]** rehydrated cache entries MUST pass through `parse_schema_map` strict validation again (or store post-validation canonical form + re-validate columns against live preview keys); consider making `preview_columns` a required positional param of `parse_schema_map` so no caller can silently skip existence validation; do NOT add a third parsing-helper layer.
- R-3's harvest-site re-validation still runs on cached maps (provenance-independent guard — unchanged).
- Store cache in state DB (new table or `schema_json` reuse — coder's call; SCHEMA_VERSION bump if new table).
- **[carried R-12 audit, BINDING]** keep the exact pipeline shape R-12 establishes: preview → `_close_stream_best_effort` → verdict (**cache hit or LLM**) → **fresh** bulk open. A cache hit must NOT reuse the preview iterator (fast lookup makes it tempting) — that would fork the row model and make `rows_scanned`/`scan_cap`/truncation cache-dependent. Re-derive the fingerprint from the same preview key union; re-validate through `parse_schema_map`; cache-hit counter = bounded scalar in the category summary (summaries ride `manifest["categories"]` verbatim).

### R-11 — Config wiring or removal (P2, ~0.5 dd, AFTER R-7)
Row: wire `seq_len`→`max_chars` derivation and `verifier`→freshness-strategy selection, or delete keys. Fixes M-2.
- Prefer wiring: `max_chars` derives from per-category `seq_len` (documented formula, e.g. chars ≈ seq_len × 4 with floor/ceiling — auditor rules); `verifier` selects the R-7 strategy (`python_ast_exec`, `java_static`, `sympy_symbolic`→passthrough, `factual_qa`→passthrough).
- grep acceptance: every key in `categories.yaml` read by code, or key removed. R-9's config validation must then enforce the full schema (coordinate).

### R-15 — Test expansion & harness hardening (P2, ~2 dd, AFTER R-5/R-7/R-10)
Row: all untested §4 paths; `HAS_FRESHNESS_AUDITOR` injectable; mock API mirrors hub 1.x contract (incl. `datetime` `last_modified`); probe-derived regressions. **Rebase acceptance: "≥25 tests" already exceeded (73+) — the binding target is ≥85% coverage of the harvester module** and green-with-and-without `dataset_freshness_auditor` importable.
- **[carried R-10 audit, first-touch]** doc tidy in `tests/test_remediation_r10.py` (:467-472 comment describes the iter-2 rejected implementation — must state the shipped `re.split` C-tokenizer model) + scope the "byte-identical to pre-R-10" claims (module docstring :1024, r10 test header) to exclude the RC2 row-split corrections + 6.1 qualifier on the output-identity clause.
- **[carried R-10 audit]** slicer coverage: degenerate inputs ("" / whitespace-only / SyntaxError / decorator-without-def / one-liner) as repo tests, decorated-follows-undecorated adjacency pin, decorator-anchoring pinned on the CI matrix (3.11/3.13 — makes the "verified on CPython 3.14" claim evidential).
- **[carried R-1]** pin strict-path negatives: numeric/garbage `is_raw_code_file`, non-string `header_col` as unit tests.
- **[carried R-3]** pin last_modified-only reset + interleaved-error streak semantics (post-R-5 decision).
- **[carried R-4]** pin `cross_category_duplicates==1` across sha bumps; race-branch pin is MOOTED BY DELETION (R-2 removed the branch — record, don't resurrect).
- **[carried R-6 audit]** pin the 3.12 tokenization floor (or f-string-internal codemod behavior) in the CI matrix; green-with-auditor tests for BOTH external hook contracts — `revise_python_record` (call shapes, no-change authority, exception degradation) and `audit_python_record` (non-mutation of `deprecated_symbols`) — both now load-bearing in two stages.
- Mock `DatasetInfo` per hub 1.33: `sha`, `gated`, `last_modified: datetime`, sort key `trending_score` (snake_case — the camelCase fallback is 0.x-only; test both if requirements keep the old floor).
- `main()` paths: config loading, unknown `--category`, incremental manifest, missing-yaml (post-R-9).
- **[carried R-12 audit]** pin: (i) all-fail discovery performs NO `_migrate_legacy_tree`/`_reconcile_staging_versions`/`_compact_category` call + staging bytes unchanged; (ii) 2-sources-fail + answering-source-returns-zero ⇒ no abort, 2 errors, `datasets_harvested==0`; (iii) a `cleanup`-only closer double (real `datasets.IterableDataset` shape) + F2/F7 teardown shapes if hardened; (iv) loader-double contract note/assertion (loader called twice on accepted datasets) so a future shared one-shot iterator can't silently zero-yield "pass"; (v) mid-scan non-`StopIteration` stream-error class (F6) if R-16 changes routing.
- **[carried R-13 audit]** pin: record-level byte-identity cached-vs-LLM (`train/eval/quarantine/revised.jsonl` + staging equal **modulo `harvested_at`**); `hits+misses == verdict consultations` incl. failed attempts; "a cache HIT performs no DB write" (`created_at`/`updated_at` unchanged); healthy-DB v4→v5 migration field-preservation assert (not just mirror counts); modality/prompt-version staleness pin once R-16 rules.
- **[carried R-13 audit, doc]** if the four auditor-mandated rewordings did not ride the R-13 commit, land them here as first-touch: module-bullet MISS/coercion wording, operator-recovery cache-row sentence, hits/misses comment, `reason`-length claim.
- **[carried R-11 audit, BINDING doc+pin pass]** on `tests/test_remediation_r11.py`: :204-207 prose scope to record-generation parity (or keyless wording — freshness is a separate axis); :31 → "(a config carrying neither key stays valid)"; :312 instructive failure on missing `seq_len` (`entry.get` + explicit message, not bare KeyError); add disclosure-PROSE assertions (module docstring contains 1024/1200/1536 + shipped seq_len value — prose drift goes red independently of numeric pins); J1 scoping clause at disclosure sites ("generic path; the python raw-code path budgets the sliced full_code"); G3: replace the substring live-read scan with a comment/string-excluded AST scan excluding `validate_config`-only reads; add `"allowed:"` asserts to the remaining 3 repr-format unknown-key tests (A2); refresh r9:12-13 stale prose (file no longer byte-fenced once R-15 owns it); pin non-string category-NAME via validate_config type check (closes run() `', '.join(categories)` TypeError class for free); 3.12 tokenization-floor pin unchanged.

### R-14 — Parallelism (P2, ~1 dd, LAST in P2)
Row: ThreadPoolExecutor for discovery/schema-mapping, configurable workers + per-call timeout; ≥3× wall-clock on full 7-category run; outputs identical modulo ordering.
- **[carried R-13 audit, BINDING — paste into spawn]** `HarvesterStateDB.conn = sqlite3.connect(db_path)` uses default `check_same_thread=True` (module :577) — a pool-thread `lookup_schema_map` raises `ProgrammingError` (verified firsthand). R-14's schema-mapping pool **must NOT** call `lookup_schema_map`/`store_schema_map`/`record_result`/`dataset_row` from worker threads. Approved shape needing zero DB changes: **coordinator** computes the fingerprint + does the cache lookup, **workers** do HTTP + `parse_schema_map` only (pure functions), **coordinator** does `store_schema_map` + `_record` + the fresh bulk open. Per-thread connections + WAL is the alternative and collides with L-8 (no concurrency guard). Also carry: store-before-record/bulk-open ordering, cache-independent `rows_scanned`/truncation, per-category counter attribution.
- **[carried R-11 audit, BINDING]** `FRESHNESS_STRATEGIES` is a process-global dict mutated at run()-entry by `_apply_verifier_strategies` (non-atomic `clear()`+`update()` reset; mid-reset readers fail open to passthrough). The wiring must stay single-threaded, BEFORE any pool starts; workers receive the resolved per-category strategy (immutable per-run mapping) and must NEVER call `_apply_verifier_strategies` or `check_freshness` against a mutating table. Coordinate with R-16 lockfile (multi-process case).
- Parallelize discovery + LLM schema mapping ONLY; keep per-category harvest/compaction sequential (L-8 single-process scope: staging+DB+os.replace degenerate to wasted work under concurrency, not corruption — auditor ruling — but don't extend the surface).
- **[carried R-2]** record compaction cost O(corpus)×2/category/run + staging rotation/`.tmp` sweep as acceptance notes here and in R-16.
- **[carried R-6 audit, binding]** parallelism must sit behind R-16's lockfile: `revise_category`'s pass-2 read-merge-write is not concurrency-safe, and harvest+revise share staging + DB. Acceptance must verify no interleaving of staging writers.
- Byte-diff-modulo-ordering acceptance requires deterministic compaction ordering (sort staging enumeration) — verify or add.

### R-16 — Repo/CI/ops baseline (P3, ~1.5 dd, LAST)
Row: pyproject.toml, CI (pytest+pyflakes, py 3.11/3.13), logging migration, `ensure_ascii=False`, run lockfile, rotation. **Partially pre-delivered by the cycle: git init, .gitignore, audited per-task commits — acknowledge, don't redo.**
- Remaining: `pyproject.toml` with tested dependency ranges (hub floor vs `expand`/sort-key contract — test against 0.x AND 1.x or raise floor deliberately; `datasets` compatibility with py3.14 verified or documented; libcst iff R-6 adopted it); GitHub Actions CI.
- **CI gate rule [carried baseline QAQC]:** never gate on `probe_findings.py` exit code (0 = all defects reproduce). Convert probes to a **regression sentinel**: add an `--expect-fixed` mode (or pytest wrapper) asserting all 13 probes print INFO once R-5/R-7/R-10 land; until then gate on the per-probe mapping in SKILL.md.
- `logging` migration (replace `print()`), `ensure_ascii=False` on all `json.dumps` record writes, run lockfile (concurrent instance exits with clear message), staging `.tmp` sweep + rotation policy, `YIELD_EXHAUSTED`/dead-letter operator recovery doc or CLI flag **[carried R-3/R-5]**.
- **[carried R-8 audit]** CLI-ify the DELETE-row recovery for LICENSE_BLOCKED/YIELD_EXHAUSTED/ERROR_EXHAUSTED (operator widens allowlist or fixes LLM → one command re-qualifies); optional one-off license backfill pass for pre-R-8 NULL rows; operator-doc line for the stale-block recovery path.
- **[carried R-2 craft]** convert process-prose NOTE comments (harvester ~:493, ~:1271 "QAQC iter-1" phrasing) to plain engineering notes.
- **[carried R-6 audit]** (a) purge-flag clearance: drop `version_bump_purged_to_zero` on HARVESTED re-record with records_saved>0 (bundle with the R-9 precision item); (b) cross-file corpus-count dedup for the reintegration re-record path (rare +1 over-count edge); (c) sweep `.corrupt.tmp` + manifest `.tmp` alongside staging `.tmp`; (d) MODULE SPLIT PLAN (revision stage / observability / state DB) — module is ~3167 lines; (e) nested-attribute codemod parity guard (skip rewrite when the dotted target is preceded by `.`) + negative test.
- **[carried R-10 audit]** (a) `ensure_ascii=False` is a content-fidelity landmine: raw U+2028/U+0085/U+2029 break the three `splitlines()` readers (:1461/:2133/:2178) → silent record corruption. Either keep `ensure_ascii=True` for record lines, or convert those readers to the newline-exact `re.split(r"\r\n|\r|\n")` model in the SAME change — never one without the other; (b) `_apply_token_edits` (`tokenize` module, `\n`-only rows) is self-consistent and correct — add a comment/test recording why, so nobody "fixes" it to match the slicer's C-tokenizer model; (c) probe sentinel conversion is now load-bearing (0/13 → script always exits 1): `--expect-fixed`/pytest wrapper before any CI reference; P8's detail prose is stale since R-4 (probes frozen — don't quote); (d) run `git worktree prune` during baseline setup (done for the two R-10 scratch trees).
- **[carried R-12 audit]** (a) `HARVESTER_VERSION` bump to 0.9.0-r12+ IS A NAMED R-16 ACCEPTANCE ITEM (deferral was ruled acceptable only because r6:434 pins the literal — bump + pin adaptation together, don't let it harden); (b) migrate the new discovery `print("WARNING …")` to `logging` AND newline-sanitize the bounded exception text (crafted server bodies can fake console lines until then); (c) optional `datasets_truncated` category counter — aggregate only, never a status; (d) `_close_stream_best_effort`: try the next closer when one raises (F2) + bounded stream-close warning channel; operator note that rows PULLED rise by preview+probe per reopened dataset while the examined ceiling is unchanged (F3); (e) generalize R-6(a) flag-clearance: `version_bump_purged_to_zero` clears on reintegration re-record, but `rows_scanned`/`truncated` legitimately PERSIST (they describe the last harvest scan, carried via copied `schema_json`) — document the distinction, no blanket-clearing; (f) surface `rows_scanned`/`truncated` in the manifest notes (`_RECORDS_SAVED_NOTE` / small `scan_semantics` note) so consumers need no docstring archaeology; consider `final_payload.pop("truncated", None)` before setting for provenance independence (R-12 audit finding 12).
- **[carried R-13 audit]** (a) schema-cache named decisions: eviction/max-age using existing `updated_at` OR documented manual recovery (`DELETE FROM schema_map_cache…`); clear-cache / `--no-schema-cache` operator path (also the only way to force a re-judge of a sticky cached rejection); prompt-version and/or modality cache discriminator OR explicitly accepted staleness (verified gap: same dataset+columns, modality code→text ⇒ HIT, old verdict reused); `reason` length cap in `parse_schema_map`; optional cache introspection (rows, age distribution); (b) `HARVESTER_VERSION` is now a **second-cycle** deferred bump (r10→r13) — bump once to e.g. `0.9.0-r16` AND move `test_remediation_r6.py:434`'s literal pin in the SAME change; (c) optional hit-time conditional re-store ONLY if healing wanted (canonical bytes differ) — never unconditional (one commit per cached verdict spends the Opt-1 saving).
- **[carried R-11 audit]** (a) operator visibility: per-category summary scalars `max_chars` + `freshness_strategy` in harvest_manifest (closes the G4 passthrough-invisibility gap; no console line needed); (b) README/run-notes line for the shipped 1200→1024 budget tightening (owner may instead set `seq_len: 300` — OWNER config decision, not code); (c) document at cache sites that `seq_len`/`max_chars` are deliberately NOT in the fingerprint (verdict is column-determined; budget applied post-hit); (d) `none`/`passthrough` config alias OR document that passthrough is only reachable via the two science spellings; (e) startup warning (or require-key) when `license_missing_policy` absent — DEFAULT-BOTH permissive residual; (f) optional: type-check non-string category names in `validate_config` (pre-existing run()-join TypeError class, A-1 record).
- Verify `datasets` actually installs/works in target env (audit Appendix C anomaly).

### A-1 — Audit closure addendum (orchestrator-owned, after P3)
Append an addendum to `AUDIT_REPORT.md` recording **[carried R-2/R-4 auditor]**: band-closure verdicts; ratified semantics (`records_saved` = present-in-corpus; `train_rows`/`eval_rows` = new-this-run); C-4 remainder (MinHash near-dup deferred as audit-optional); legacy one-time split reshuffle; pre-fix mixed-version attribution limit; mixed-source/torn-file orphan edges (external-corruption-only, self-extinguishing); mooted suggestions (race-branch pin); final probe sentinel status; residual P2/P3 items deliberately deferred. **[carried R-10/R-12 audits]** also record: header-excludes-decorators + decorator-counting-window ratifications, widened C-4 near-dup sub-class (decorated variants, `@cache` split-flip demo), repaired non-newline-separator truncation class, 0/13 milestone with unmodified probe file; R-12 probe-over-literal truncation deviation, `rows_scanned`/`truncated` semantics definitions, discovery-outage taxonomy (no state row/no attempts vs LOAD_ERROR dead-letter path), M-4 transport cost note; R-13 ratifications (category-in-key w/ named modality/prompt-version gap, verdict persistence across runs = H-6 persistence accepted, damage bounded by live-key re-validation, no TTL by ruling; rejected-verdict stickiness + cache-row-delete recovery; sha-independence strengthens reproducibility; no-eviction + `reason`-length residual; 4→5 re-backfill phantom-row class), and the truthful acceptance split: identical-catalog 0-calls = skip-driven, version-bump-identical-columns = cache-driven; R-11 ratifications (keyless-only 1200 budget parity with shipped-1024 named deliberate tightening; verifier wiring behavior-neutral for the shipped yaml — 4 categories' passthrough == pre-existing default; two verifier namespaces; 1536 secondary threshold disclosed-and-pinned; 4-level unknown-key hard rejection as intentional M-2 recurrence guard + compatibility break; license DEFAULT-BOTH; DEPRECATED_SYMBOLS identity), test-prose survivor r11:204-207 as first-touch doc item (not open defect), and the pre-existing non-string category-name run()-join residual.

---

## 4. Cycle protocol (canonical: `.opencode/skills/remediation-cycle/SKILL.md`)

- Roster: coder = `glm-5.3#high` · qaqc = `deepseek-v4.1-flash-1017#high` · auditor = `deepseek-v4-pro-0813#max` · orchestrator inherits session model. Swap = one-line frontmatter edit in `.opencode/agents/*.md`.
- Per task: coder → qaqc → auditor, serial, max 3 iterations; QAQC FAIL or auditor REJECT consumes one; exhaustion → BLOCKED entry + user escalation.
- Session continuity: iteration ≥2 resumes the SAME coder/qaqc/auditor sessionID (context retention; proven in P0 band).
- Every spawn prompt is self-contained: task row verbatim + acceptance criteria verbatim + this plan's brief for the task + state (HEAD, dirty-tree protocol) + probe mapping + prior-iteration feedback verbatim.
- QAQC battery (standing): pytest full suite · pyflakes (module+tests+qa_qc) · probe run (per-probe lines, never exit code) · byte-identity of untouched suites/probes · **EOL audit (R-10/R-11 harness record: coder-agent writes can silently flip LF repo files to CRLF on Windows — for every modified text file: CR count 0, `git diff --numstat` semantic-scale, `git hash-object` == LF-normalized blob hash; QAQC's own artifact scripts must write UTF-8/LF)** · scope = expected files only · firsthand adversarial scripts in `qa_qc/reports/` · falsification (new tests must fail against pre-fix commit — worktree method, never `git stash` on a dirty tree) · deviation ratification protocol (Item-D / E-1-E-2 precedents: minimal, intent-preserving, mandated-by-handoff, verified against both modules where applicable) · **truthfulness sweep is TASK-SCOPED, not iteration-scoped (R-11 lesson: every claim in the task's diff — including regions written in earlier iterations — must be re-audited when the facts they describe change; G-class flags that contradict shipped config are material, not soft)**.
- Bookkeeping per approval: commit `R-n: <title> [<findings>] [audited(, N iterations)]` → cycle-log entry (iterations, files, probes retired, evidence paths, rulings, carried suggestions) → ✅ DONE prefix on the §6 row. Orchestrator never edits source/tests/probes.
- Safety rails: one coder at a time; no test-weakening; dependency additions need auditor approval (R-6/libcst is the known upcoming case); output-layout migrations check for live `harvested_datasets/` data first (currently none).

## 5. Band completion criteria

| Band | Done when |
|---|---|
| P1 (R-5,R-7,R-8,R-9,R-6) | H-1b/H-2/H-3/H-4/H-5 + M-6 closed; probes 3/13 (P2a/P2b/P3 gone after R-7… P5×3 gone after R-5); revision stage demonstrated end-to-end (quarantine → revised → reintegrated) |
| P2 (R-10,R-12,R-13,R-11,R-15,R-14) | **Probes 0/13** (sentinel mode); coverage ≥85%; dead config eliminated; ≥3× parallel speedup with byte-identical-modulo-order outputs |
| P3 (R-16) + A-1 | CI green on push; no print() in library paths; lockfile; probe sentinel wired into CI; audit addendum appended |
