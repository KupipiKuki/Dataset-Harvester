# Project state handoff — independent audit package

**Issued:** 2026-12-10
**Prepared by:** the orchestrator/auditor agent (DeepSeek V4.1 Flash 1017)
**Audience:** an independent auditor with repo access, no prior context
**Purpose:** assess project state, process integrity, and open risks — not to
re-do the engineering cycle, but to judge whether the work and the way it was
done can be trusted.

---

## 0. How to use this document

Every claim below is tagged:

- **[V]** — verified by the issuing agent on 2026-12-10 (command re-run or file
  read at that time). These can be re-checked cheaply.
- **[R]** — reported by the role that did the work, recorded in the cycle log,
  not re-run by the issuer during handoff preparation.
- **[O]** — owner decision or direction, recorded verbatim where possible.

The auditor is expected to spot-check **[V]** claims and independently sample
**[R]** claims. Disagreements between this document and the repos are findings.

---

## 1. Repository inventory

| Repository | Path | Visibility | Role |
|---|---|---|---|
| `KupipiKuki/Dataset-Harvester` | `C:\Git\Dataset Harvester` | public, Apache-2.0 | acquisition software |
| `KupipiKuki/Dataset-Harvester-Operations` | `C:\Git\DatasetHarvester_Ops` | **private** | corpus releases, evidence, tooling |
| `KupipiKuki/Corpus-Architect` | `C:\Git\Corpus Architect` | public, Apache-2.0 | requirement → judgement → routing (design stage) |

**States at issue [V]:**

| Repo | Branch | HEAD | Working tree |
|---|---|---|---|
| Dataset-Harvester | `main` | `f82f0f0` | clean |
| Dataset-Harvester (feature) | `codex/kaggle-source-plan` | `762bfc9` | merged into main, retained |
| Dataset-Harvester-Operations | `master` | `e4395d9` | clean, 584 LFS objects |
| Corpus-Architect | `main` | `b8f8474` | clean |

**Harvester scale [V]:** `gemma_dataset_harvester.py` = 588,893 bytes /
12,092 lines; 37 test files, 27,638 test LOC.

---

## 2. Battery state [V]

Run on 2026-12-10 against `main` @ `f82f0f0`:

| Check | Result |
|---|---|
| `python -m pytest tests -q` | **990 passed, 1 skipped** |
| `python -m pyflakes gemma_dataset_harvester.py` | exit 0 |
| `python qa_qc/probe_findings.py --expect-fixed` | exit 0 (0/13 probes confirmed) |
| `git status --porcelain` | clean |

**Auditor note:** the probe sentinel's *default* exit code is deliberately not a
gate (documented in `handoffs/README.md` §9). Use `--expect-fixed`.

---

## 3. What the project is

A dataset harvester that builds training corpora for specialist models ("NCM" —
next-concept-model specialists steered by an SSM). It acquires from public
sources, applies gates (licence, split integrity, provenance, schema), and
exports a verified corpus.

Three layers are now designed, of which two are software and one is scaffolding:

```
Project Architect   states a requirement                   (their system)
Corpus Architect    plans, judges, routes                  (design stage)
Dataset Harvester   gathers, reports mechanical facts      (built, 990 tests)
```

The governing rule: **the harvester checks only what it can prove; suitability
is the Corpus Architect's judgement.** See Corpus-Architect `docs/CONTRACT.md`
§3 for the division-of-judgement table.

---

## 4. Task history (cycle log summary)

The ledger is `qa_qc/cycle_log.md` in the harvester. Recent entries in order
[V — read from the file]:

| Task | Outcome |
|---|---|
| R-1 … R-16 (remediation) | complete; band closed |
| SRC-RETIRE-1, DUP-CHECK-1, DEFER-UNVERIFIED-1 | complete |
| HARDEN-1, HARDEN-2 | complete (crash-window durability) |
| Release R-2026-12-05 | built, verified, published **private/internal** |
| R14-FLAKE-1 | complete (test determinism) |
| KAGGLE-1 | complete — provider boundary |
| KAGGLE-2 | complete — pinned Kaggle reads |
| KAGGLE-3 | complete — cross-provider duplicate attribution |
| HANDOFF-1 | complete — HF discovery metadata + opt-in filter |
| OpenML / Zenodo investigation | complete — **decision: leave as researched** |
| interim → Corpus Architect rename | complete |

Each completed task has a cycle-log entry naming its commits, gate results,
rulings, and evidence paths. **The auditor should sample 2–3 entries and verify
their claims against the repo** — this is the highest-value check available.

---

## 5. Model roles and the agentic process

### 5.1 Assigned roster (owner direction, this phase)

| Role | Model | Function |
|---|---|---|
| Orchestrator / **Auditor** | `mistral/deepseek-v4-1-flash-1017` | issues handoffs, re-runs batteries, judges returns, commits |
| **Coder** | `mistral/zai-glm-5-3-flash` | implements one task per iteration |
| **QAQC** | `mistral/mistral-large-4` | independent verification, PASS/FAIL |
| Third-family checker | `alibaba-token-plan/qwen3.8-flash` | available for adversarial spot checks |

**Disclosure the auditor should weigh:** coder, QAQC and auditor are **all
served through the `mistral` provider**. They are three distinct model families
(GLM, Mistral, DeepSeek), but provider isolation is absent. This was disclosed at
the time (`qa_qc/cycle_log.md`, R14-FLAKE-1 entry) and accepted. Independence
between roles is therefore **family-level, not infrastructure-level**.

### 5.2 The cycle (one task at a time, never parallel)

```
orchestrator: read task + plan + cycle log; confirm HEAD/tree
      │ issue coder handoff (self-contained, immutable once issued)
      ▼
coder: implement + regression tests; leave tree dirty; do NOT commit
      │ return report + HANDOFF RETURN block
      ▼
orchestrator: scope check, RE-RUN battery, claim audit, falsification
      │ issue QAQC handoff with the coder's report verbatim
      ▼
QAQC: independent battery, firsthand checks, mutation/falsification; PASS/FAIL
      │ FAIL → iteration++ (cap 3) → back to coder
      ▼
auditor: read-only judgment (root cause, invariants, coherence, test adequacy)
      │ REJECT → iteration++  |  APPROVE → bookkeeping
      ▼
commit; cycle-log entry; queue advances
```

**Rules enforced throughout** (source: `handoffs/README.md`, repo root):

- One task in flight; no parallel coder work.
- Cap = 3 iterations per task (a QAQC FAIL or auditor REJECT each consumes one).
- The orchestrator **never edits source or tests**; all code changes come from a
  coder.
- Tests and probe assertions may never be weakened to get green.
- Falsification uses `git worktree`, never `git stash` on a dirty tree.
- EOL discipline: every modified/new text file has CR = 0.
- Do not commit task work together with workflow/config changes.

### 5.3 Evidence conventions

- Raw command logs are the source of truth: one file per command, header,
  verbatim output, exit code, sha256 in a manifest.
- Reports are per-role and never overwrite each other: coder notes, QAQC report,
  auditor report, orchestrator verification.
- A claim without a log line is a claim, not evidence.
- Historical evidence is never rewritten; corrections are added, not edited.

### 5.4 Honest process deviations recorded

The auditor should know these happened and were disclosed:

1. **R14-FLAKE-1** — one test (`test_module_has_no_kaggle_import_text`) was
   rewritten to an AST-based check. Justified: the original substring ban became
   impossible when a guarded import was mandated. Recorded, ratified.
2. **HANDOFF-1** — two exact-value pins (`tests/test_remediation_r8.py`,
   `r15.py`) were updated because the task changed the tuple they pin. The
   handoff's "all existing tests byte-identical" fence was **over-broad — a
   handoff defect by the issuer**, documented in
   `qa_qc/reports/HANDOFF-1_iter1_auditor_ruling.md`.
3. **KAGGLE-1** — a coder attempt failed by context exhaustion and was reverted;
   a second attempt completed. Both recorded.
4. **KAGGLE-3** — auditor used "officer audit" once; corrected to "auditor
   pass"; the audit was performed inline and recorded in the cycle log rather
   than as a separate file.

---

## 6. Data integrity guarantees (harvester)

Mechanisms the auditor can inspect in code and tests:

- **Versioned staging + atomic compaction** (`_compact_category`,
  `_atomic_write_jsonl`): stage-then-commit ordering.
- **Split ownership** (`content_index`): first writer owns the split; later
  duplicates follow it; no train/eval leak from dedup.
- **Provenance sidecars** (`provenance.v2`): revision, checksum, pin evidence,
  split role, and (for non-HF) provider fields.
- **Export gate** (`--export-check`): licence, split role, provenance, revision
  pinning; blocks what it must.
- **Provider-qualified identity** (`qualified_dataset_key`): HF ids unchanged,
  other providers namespaced, so existing state and ledgers are not orphaned.

**Known integrity limits, stated in code:**

- `unit_tests` is carried and exported but **never executed**; the python
  verifier checks only deprecated symbols.
- Dedup keys on `full_code` only, so identical code with different tests dedups
  as one content.
- Cross-provider duplicate attribution counts **true skips only**
  (`sum(duplicate_sources) == duplicates_skipped`).

---

## 7. Release R-2026-12-05 (published corpus)

**[R]** — verified during the restore, recorded in the ops repo:

| Item | Value |
|---|---|
| Zip SHA-256 (3 identical copies) | `ddd286b74b2f4c926d053bead7bf1d5f0825c79aa7f1baebf4a492dff2b22b39` |
| Frozen DB SHA-256 | `a46f5997…` (schema v10) |
| Corpus | 29,337 rows (26,514 train / 2,823 eval), 90 sources, 5 categories |
| Ledgers | 9 retired, 5 deferred, 58 licence decisions, 1 split-role |
| Package vs `SHA256SUMS` | 30/30, 0 mismatches |
| Publication class | **Private / internal — no public redistribution** |

The ops workspace was destroyed by a drive failure (`O:`) and restored from an
archive; integrity was re-verified and recorded in
`DatasetHarvester_Ops/RESTORED_LAYOUT.md`.

---

## 8. Open questions and risks

### 8.1 Blocking (must be decided before Corpus Architect implementation)

- **Confidence measure.** Owner rule: pass to the primary architect at ≥75%
  confidence. **No confidence figure exists anywhere today** — the LLM verdict is
  binary `{accept, reason}`. Candidate measures are recorded in
  `Corpus-Architect/docs/CONTRACT.md` §9b; a deterministic one is recommended.
- **Test execution placement.** Criteria may require a test suite; `unit_tests`
  is carried but never run. Decision needed: is test execution a harvester
  verifier (mechanical) or a Corpus Architect QAQC check (judgement)? This
  decides whether code specialists can be graded at all.

### 8.2 Non-blocking open questions

- Archive re-admission identity (Corpus-Architect `docs/CONTRACT.md` §9, item 4).
- Lessons-learned as feedback vs reference only (§9, item 5).
- Prose verification placement (§9, item 6, folded into the test-execution
  question above).

### 8.3 Risks

| Risk | Assessment |
|---|---|
| **Same-provider coder/QAQC/auditor** | Family-independent, infrastructure-shared. Cross-family scepticism is weaker than the protocol assumes. |
| **Verdict irreproducibility** | Measured 2026-12-08: schema verdicts are unstable on borderline content and biased by the dataset name. A single accept/reject is provisional there. |
| **`unit_tests` unexecuted** | Correlation risk: corpus passes gates without the tests that define quality. |
| **Single-copy ops tooling** | `tools/` and ~0.8 GB evidence are not under git outside the ops repo; now pushed, but the ops repo is the only copy. |
| **Corpus Architect is design-only** | No implementation. The 75% gate cannot be built until the measure is chosen. |
| **Kaggle value uncertain** | Built and tested, but content is narrow (code-QA only). Owner judgement: low value, keep for option. |

---

## 9. Recommended audit focus

In priority order:

1. **Sample three cycle-log entries** (suggest KAGGLE-2, HANDOFF-1, HARDEN-2) and
   verify their stated commits, gate results and evidence paths exist and match.
   This is the cheapest way to test whether the process is honest.
2. **Re-run the battery** and compare to §2. A mismatch is a finding.
3. **Test the `unit_tests` claim**: find the code path and confirm nothing
   executes it. If true, assess whether the corpus quality claim is overstated
   anywhere in the documentation.
4. **Inspect the release fingerprint** in the ops repo (zip hash, frozen DB,
   `SHA256SUMS`) against §7.
5. **Review the falsification evidence** for HANDOFF-1 and KAGGLE-2 — the reports
   claim mutation-proven tests; confirm the mutations actually fail them.
6. **Judge the process deviations** in §5.4: were they justified, disclosed, and
   minimal?

---

## 10. Where to look

| Question | File |
|---|---|
| Process rules | `handoffs/README.md` |
| Task ledger | `qa_qc/cycle_log.md` |
| Current design contracts | `Corpus-Architect/docs/CONTRACT.md`, `docs/HARVEST_HANDOFF.md` |
| Harvester operational notes | `live/LIVE_RUN_NOTES.md` |
| Release integrity | `DatasetHarvester_Ops/RESTORED_LAYOUT.md` |
| Deferred ideas | `docs/DATASET_HISTORIAN_PROPOSAL.md`, `docs/DATASET_GENERATOR_CONTRACT.md` |
| Systematic review history | `AUDIT_REPORT.md`, `REMEDIATION_PLAN.md` |

---

## 11. Statement of scope

This handoff reports state as observed on 2026-12-10. It does not assert that
the corpus is correct, that the design is complete, or that the process was
flawless — it asserts what was done, what was measured, and what remains
undecided. Where the issuing agent was also a participant in the process (as
auditor), that is disclosed in §5.1 and §5.4.
