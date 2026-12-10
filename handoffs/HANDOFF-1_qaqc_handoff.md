# QAQC Handoff — `HANDOFF-1` (iteration 1)

> **Execution mode:** A (repo access + shell)
> **Issued:** 2026-12-08 by the orchestrator
> **Repo:** `C:\Git\Dataset Harvester`
> **Branch:** `codex/kaggle-source-plan`
> **Base commit (HEAD):** `53ca89b`
> **Working tree:** DIRTY — expected change set:
> `gemma_dataset_harvester.py`, `tests/test_remediation_r8.py`,
> `tests/test_remediation_r15.py` (modified);
> `tests/test_discovery_filter.py`, `handoffs/HANDOFF-1_*.md`,
> `qa_qc/reports/HANDOFF-1_*.md` (untracked).

---

## 1. Your role

You are **QAQC**: independent verifier, different family from the coder (coder
GLM-5.3-Flash; you Mistral Large 4). Skepticism, not repair.

- Do not modify source or tests. Evidence only under `qa_qc/reports/`.
- FAIL with specifics if anything is unmet.
- `HF_TOKEN` is in the environment; you may use it for evidence, but tests stay
  offline.

---

## 2. Objective (verbatim from the coder handoff §2.3)

> - **E1. Tags restored.** `_LICENSE_EXPAND_PROPERTIES` includes `"tags"`; a
>   candidate's tags are visible to the descriptor helper. The contract fallback
>   (TypeError / HTTP-400 → plain call) still works unchanged.
> - **E2. Descriptor helper.** Pure, total, bounded: handles `tags=None`,
>   malformed tags, and doubles with no `.tags`. Unit-tested.
> - **E3. Filter, off by default.** With no discovery config the candidate set,
>   ordering, counters and outputs are byte-identical to `53ca89b` (prove with a
>   fixture/worktree diff).
> - **E4. Filter semantics.** `modals`, `tasks`, `min_size`, `exclude_variants`
>   each behave as specified, **including the keep-on-missing-metadata rule**;
>   `discovery_filtered` counts what was dropped.
> - **E5. Config validated loudly.** Bad discovery configs fail before any work
>   with one bulleted ConfigError naming exact key paths; a valid one is accepted.
> - **E6. Scope.** `gemma_dataset_harvester.py`, a new test file, and your report.
>   **No change to `categories.yaml`, `configs/`, or r11's registries.**

---

## 3. Coder's report (verbatim)

```
=== HANDOFF RETURN ===
TASK: HANDOFF-1 — HF discovery metadata + opt-in filter
ROLE: CODER
ITERATION: 1
MODE: A (repo access)
BASE_COMMIT: 53ca89b
HEAD_AT_RETURN: 53ca89b
TREE_AT_RETURN: 3 modified, 4 untracked
REPORT_PATH: qa_qc/reports/HANDOFF-1_coder_notes.md
BATTERY:
  pytest:           PASS 990 passed, 1 skipped (934 baseline + 56 new, 0 failed)
  pyflakes:         PASS exit 0
  probes-sentinel:  PASS exit 0 (0/13 confirmed)
  help:             PASS (--discovery-config listed)
  scope:            DRIFT tests/test_remediation_r8.py, tests/test_remediation_r15.py — the two DECLARED pin updates
  byte-identity:    CLEAN (worktree diff 53ca89b vs tree IDENTICAL)
  eol:              CLEAN (CR=0)
CRITERIA: E1–E6 all MET (E6 MET WITH DECLARED DEVIATION: the two expand-tuple pins)
TESTS_ADDED: 56  # tests/test_discovery_filter.py
FILES_CHANGED:
  - gemma_dataset_harvester.py — expand tuple +tags; descriptor/variant-rule/filter/
    config-validation; harvest_category discovery_filter param + filter block +
    counter; --discovery-config flag + run() wiring
  - tests/test_remediation_r8.py — line 513 pin updated (DEVIATION)
  - tests/test_remediation_r15.py — line 682 pin updated (DEVIATION)
  - tests/test_discovery_filter.py — NEW, 56 items, offline
DEVIATIONS:
  - the two expand-tuple pins updated (strictly stronger: 5 properties, not 4)
RISKS_FOR_AUDITOR:
  - exclude_variants regex false-positive class documented; min_size bucket ladder;
    missing-metadata policy kept everywhere; discovery_filtered conditional key
UNVERIFIED:
  - live-hub FALLBACK against a hub rejecting tags (ASSERTED from unchanged code)
  - smokes re-run (ASSERTED byte-identical via worktree diff)
VERDICT: NEEDS-DECISION
=== END RETURN ===
```

**Auditor ruling already recorded** (`qa_qc/reports/HANDOFF-1_iter1_auditor_ruling.md`):
the two pin updates are **ACCEPTED** — each is an exact-value update forced by
E1, nothing loosened, and the fence in the original handoff was over-broad.
**Use this `tree_audit` invocation** (the literal one in the coder handoff
predates the ruling):

```powershell
python qa_qc/tree_audit.py --expect "gemma_dataset_harvester.py,tests/test_remediation_r8.py,tests/test_remediation_r15.py" --allow-untracked "tests/test_discovery_filter.py,handoffs/,qa_qc/reports/"
```

**Orchestrator verification already performed (reproduce, do not trust):**
- 990 passed / 1 skipped; pyflakes 0; tree audit PASS with the corrected scope.
- Expand tuple = `("cardData", "gated", "lastModified", "sha", "tags")`.
- Both pin diffs read in full: exact-value updates only.
- **Live filter probe (real Hub, my own):** physics 9→5 (dropped `modality:3d`,
  `video`×2, `document+image`), chemistry 9→6 (3 MMLU), electrical 9→4 (5 MMLU/
  task695). **Zero false positives; `camel-ai/physics` and `nvidia/PhysicsNeMo`
  kept.**

---

## 4. Mandatory battery

```powershell
python -m pytest tests -q
python -m pyflakes gemma_dataset_harvester.py tests/test_discovery_filter.py
python gemma_dataset_harvester.py --help
python qa_qc/probe_findings.py --expect-fixed
python qa_qc/tree_audit.py --expect "gemma_dataset_harvester.py,tests/test_remediation_r8.py,tests/test_remediation_r15.py" --allow-untracked "tests/test_discovery_filter.py,handoffs/,qa_qc/reports/"
git diff 53ca89b --stat
```

### Firsthand requirements (the four that matter)

1. **E3 byte-identity — verify independently.** Build your own `53ca89b`
   worktree and run the same offline fixture harness on both trees (the coder's
   is at `<Temp>\opencode\handoff1-e3\probe_e3.py`; do not just trust it —
   confirm the harness actually exercises discovery→summary, and that the
   "identical" claim covers candidate **ids, order, counters**, and that
   `discovery_filtered` is **absent** unconfigured.
2. **E4 keep-on-missing — reproduce on the live Hub**, not only fixtures.
   Confirm `camel-ai/physics` (no modality, task `text-generation`) survives
   `modals: ["text"]`, and that a no-tags dataset survives.
3. **The two pin updates** — confirm they are the ONLY changed assertions in
   those files (no other edit hidden in the diff).
4. **E5** — a handful of invalid discovery configs fail loudly before any work
   with bounded, path-naming errors.

Also: confirm `categories.yaml`, `configs/`, and every `CONFIG_*_KEYS` registry
are untouched (E6), and that no network call was added to the test suite.

---

## 5. Verdict rules

**FAIL** if: a battery item fails; an acceptance criterion is unmet; the
keep-on-missing rule does not hold on live or fixture data; E3's byte-identity
claim is false or the harness does not actually exercise it; a non-pin test
assertion was weakened; scope drift beyond the 3 modified + declared untracked;
`categories.yaml`/`configs/`/registries touched; EOL broken; the coder
overclaims.

**PASS** only when all clean.

---

## 6. Return contract

Write `qa_qc/reports/HANDOFF-1_iter1_qa.md` (README §7.6 skeleton). Append and
paste the same block:

```
=== HANDOFF RETURN ===
TASK: HANDOFF-1 — HF discovery metadata + opt-in filter
ROLE: QAQC
ITERATION: 1
MODE: A (repo access)
BASE_COMMIT: 53ca89b
HEAD_AT_RETURN: <sha>
TREE_AT_RETURN: <n> modified, <n> untracked
REPORT_PATH: qa_qc/reports/HANDOFF-1_iter1_qa.md
BATTERY:
  pytest:           PASS <n> passed, <n> skipped | FAIL <n> failed (<ids>)
  pyflakes:         PASS exit 0 | FAIL <n> findings
  probes-sentinel:  PASS exit 0 | FAIL <n> confirmed
  help:             PASS | FAIL
  scope:            CLEAN | DRIFT <paths>
  byte-identity:    CLEAN | VIOLATION <paths>
  eol:              CLEAN | VIOLATION <paths>
CRITERIA:
  E1 "<criterion>"  MET | UNMET — <evidence>
  ... E2..E6
FIRSTHAND:
  - <item>          PASS | FAIL | NOT RUN — <result>
DISPOSITIONS:
  - r8/r15 pin updates  ACCEPT | REQUIRE-CHANGE — <ruling>
FAILURES:
  1. <failure> — evidence — required change
FLAGS_FOR_AUDITOR:
  - <judgment call>
UNVERIFIED:
  - <claim>
VERDICT: PASS | FAIL
=== END RETURN ===
```

---

## 7. Fences

- Do not modify `gemma_dataset_harvester.py`, `tests/`, `qa_qc/*.py`, configs.
- Do not touch `tests/test_remediation_p0p1_iter4.py` (CRLF).
- No commit/stash/checkout. No network in any check you write.
- Fresh scratch/worktrees under `C:\Users\jmc53\AppData\Local\Temp\opencode\`.
