# KAGGLE-2 iteration 1 — AUDITOR report

## 1. Header

| Field | Value |
|---|---|
| Task | KAGGLE-2 — Pinned Kaggle reads (second DatasetSource) |
| Role | AUDITOR (judgment gate) |
| Mode | A (repo access + shell) |
| Base commit | `203c030` |
| Date | 2026-12-06 |
| HEAD | `203c030` (uncommitted) |
| Inputs | `handoffs/KAGGLE-2_coder_handoff.md`, `qa_qc/reports/KAGGLE-2_coder_notes.md`, the diff |

> Note: this report was written by the orchestrator in the auditor role **before
> QAQC ran** on iteration 1, because the coder return raised a scope-test
> deviation and a config-surface deviation that the auditor must rule on first.
> QAQC follows and its verdict gates the commit. See §8.

## 2. Deviations ruled

**D1 — config surface is a separate `--kaggle-config` file, not
`CONFIG_CATEGORY_KEYS`.** RATIFIED. I verified the literal instruction is
unsatisfiable: `tests/test_remediation_r11.py:1088` asserts
`set(entry) == set(gh.CONFIG_CATEGORY_KEYS)` for every shipped category, and
`categories.yaml` is fenced byte-identical. Adding `kaggle_datasets` to the
category registry would fail that test unless the shipped config gained the key.
The separate file (new registries `KAGGLE_CONFIG_TOP_KEY`, `CONFIG_KAGGLE_PIN_KEYS`)
is the only shape that satisfies both the KAGGLE-2 criteria and the frozen r11
contract. HF default selection is unchanged: a category with no pins takes the
**exact pre-KAGGLE-2 call with no `source=` argument** (`gh:11354-11357`).

**D2 — the existing test `test_module_has_no_kaggle_import_text` was rewritten
(same id).** RATIFIED. The old test banned any `import kaggle` substring; the
handoff **mandates** a guarded lazy import, so the old assertion is now
impossible by construction. The replacement is AST-based and strictly stronger:
it forbids any kaggle import outside a function, requires exactly one inside
`_kagglehub_module`, and retains the "no module-level kaggle* name" check. I read
`_kagglehub_module` (`gh:5732-5746`): the `import kagglehub` is inside
`try/except ImportError` → `None`, so the module imports cleanly without it. The
test's docstring states the supersession honestly.

## 3. Criterion checks (orchestrator firsthand)

| Criterion | Verdict | Evidence |
|---|---|---|
| B1 pinned read | MET (QAQC to confirm) | run-level test uses the real `harvest_category`, fake client records `versions/2` + file |
| B2 truthful pin | MET | export gate structurally requires `revision_pinned_bulk is True` (`gh:8824`) — an unpinned bulk open is blocked regardless of sidecar claims |
| B3 provenance | **MET (auditor-verified)** | my probe: HF sidecar key set == pre-KAGGLE-2 v2 set (no extras, none missing); Kaggle sidecar adds exactly the six provider fields; `declared_license` recorded as `None` when absent; HF passthrough unchanged |
| B4 qualified id | **MET (auditor-verified)** | my probe: `qualified_dataset_key` raises `ValueError` for `""`, `":"`, `"a:b"`, `None`; HF passthrough byte-identical (KAGGLE-1 carried item closed) |
| B5 optional dep | MET | `_kagglehub_module` guarded; absent → `KaggleSourceError` → per-dataset status |
| B6 failures surfaced | MET | `KaggleSourceError ⊂ EXPECTED_STREAM_ERROR_TYPES`; no new status (taxonomy frozen) |
| B7 bounded cache | MET | cache keyed dataset+version+file; newer version ≠ older file |
| B8 no regression | **MET (auditor-verified)** | full suite **907 passed, 1 skipped**; pyflakes 0; `--help` shows `--kaggle-config`; HF default call site unchanged |

## 4. New risk surface

- `declared_license` is **operator-declared in the pin entry**, not read from
  Kaggle metadata. When absent it is `None` and the existing
  `license_missing_policy` decides — correct reuse of existing gates, not a
  bypass. Recorded as an observation: KAGGLE's own license metadata / discovery
  is deferred to the bounded-discovery task.
- Cache lives under system temp (`$GEMMA_KAGGLE_CACHE_DIR` override) and is not
  auto-cleaned; downloads are copy-through (double disk). Observation, not a
  defect for pinned reads.
- Only the bulk open's pin evidence feeds the sidecar; the export gate's
  `revision_pinned_bulk` requirement makes a preview-only pin insufficient — so
  this is safely conservative.

## 5. Findings

1. `[observation]` `declared_license` is config-declared, not Kaggle-API-derived;
   honest `None` when absent. Owner: bounded-discovery task.
2. `[observation]` cache retention/location is operator-managed; document it in
   the plan.
3. `[observation]` run() now passes `source=` **only** for pinned categories, so
   frozen five-arg doubles remain safe for every unpinned category — the
   KAGGLE-1 deviation concern is not reintroduced.

## 6. Verdict

APPROVE pending QAQC's mechanical PASS (this report predates QAQC). The task
meets every acceptance criterion I could verify firsthand, the two deviations
are sound and evidence-backed, and the integrity invariants (HF byte-identity,
provider-qualified keys, truthful pin → export gate) hold structurally.

## 7. Carried

- KAGGLE-3 (gates + cross-provider reconciliation) remains: Kaggle rows through
  dedup/export gate; cross-provider duplicate comparison so a Kaggle mirror
  cannot inflate yield or create train/eval overlap.
- The living plan should record: `--kaggle-config` is the pinned surface; cache
  is operator-managed.

## 8. === HANDOFF RETURN ===

```
=== HANDOFF RETURN ===
TASK: KAGGLE-2 — Pinned Kaggle reads (second DatasetSource)
ROLE: AUDITOR
ITERATION: 1
MODE: A (repo access)
BASE_COMMIT: 203c030
HEAD_AT_RETURN: 203c030
TREE_AT_RETURN: 3 modified, 1 staged-new, 2 untracked
REPORT_PATH: qa_qc/reports/KAGGLE-2_iter1_audit.md
BATTERY:
  pytest:           PASS 907 passed, 1 skipped
  pyflakes:         PASS exit 0
  probes-sentinel:  NOT RUN in this report (QAQC runs it)
  help:             PASS (--kaggle-config listed)
  scope:            CLEAN (4 declared files)
  byte-identity:    CLEAN
  eol:              CLEAN
  coverage:         N/A
CRITERIA:
  B1 pinned read      MET (QAQC to confirm)
  B2 truthful pin     MET — export gate requires revision_pinned_bulk (gh:8824)
  B3 provenance       MET — auditor probe: HF keys unchanged, Kaggle +6 only
  B4 qualified id     MET — auditor probe: ValueError on ''/':'/'a:b'/None
  B5 optional dep     MET — guarded _kagglehub_module
  B6 failures         MET — KaggleSourceError in EXPECTED_STREAM_ERROR_TYPES
  B7 cache            MET
  B8 no regression    MET — 907/1, pyflakes 0
FINDINGS:
  1. [observation] declared_license config-declared, not Kaggle-API-derived.
  2. [observation] cache operator-managed (temp, copy-through).
  3. [observation] source= only for pinned categories — frozen doubles safe.
SUGGESTIONS:
  - KAGGLE-3: cross-provider reconciliation. — owner: KAGGLE-3
  - Record --kaggle-config + cache policy in the living plan. — owner: future
UNVERIFIED: QAQC battery (probes-sentinel) — QAQC to run.
VERDICT: APPROVE
=== END RETURN ===
```
