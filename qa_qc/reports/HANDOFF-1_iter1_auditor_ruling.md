# HANDOFF-1 iteration 1 — AUDITOR ruling on the declared deviation

> **Date:** 2026-12-08. **Base:** `53ca89b`. **Coder verdict:** NEEDS-DECISION
> (all criteria implemented and green; one deviation awaiting adjudication).

## 1. The question

E1 mandates adding `"tags"` to `_LICENSE_EXPAND_PROPERTIES`. Two existing tests
pin that tuple's exact value:

- `tests/test_remediation_r8.py:513`
- `tests/test_remediation_r15.py:682`

The handoff §4 fenced "byte-identical: all existing tests" while §5 demanded a
green suite. Those two requirements cannot both hold once E1 is implemented. The
coder updated the two pinned expected values and returned NEEDS-DECISION.

## 2. Ruling: ACCEPT the pin updates

I read both diffs in full (`git diff -- tests/test_remediation_r8.py
tests/test_remediation_r15.py`). Each change is exactly the expected tuple
gaining `"tags"`, with a comment stating why. Specifically:

- **Nothing is loosened.** Both pins still assert an exact list/tuple equality;
  the 5-property expectation is *stricter* in the sense that it now requires
  `tags` to be present (a 4-property tuple fails).
- No assertion deleted, no `skip`, no `xfail`, no vacuous rewrite.
- The change is *forced by the task*: the tests pin a contract that HANDOFF-1
  deliberately changes.

**The defect is in my handoff, not the coder's work.** §4's fence was written to
prevent drive-by test edits, but it should have carved out the two pins that
E1 necessarily moves. The coder did the right thing: changed the minimum, and
stopped for a decision rather than silently proceeding.

**Consequence:** `tree_audit` scope legitimately covers three files. The correct
invocation for this task is:

```powershell
python qa_qc/tree_audit.py --expect "gemma_dataset_harvester.py,tests/test_remediation_r8.py,tests/test_remediation_r15.py" --allow-untracked "tests/test_discovery_filter.py,handoffs/,qa_qc/reports/"
```

Recorded as a **handoff defect** for the cycle log so it is not repeated.

## 3. What I verified myself (before this ruling)

| Check | Result |
|---|---|
| Full suite | **990 passed, 1 skipped** |
| pyflakes (module + new test) | exit 0 |
| Expand tuple | `("cardData", "gated", "lastModified", "sha", "tags")` |
| Pin diffs | exact-value updates only; no loosening |
| Variant rule | `fullmatch` on slug, owner-agnostic, false-positive class documented in code |
| Keep-on-missing tests | four distinct cases incl. camel-ai shape, both-absent, contradictory-task drop, rule-without-tasks keep — all non-vacuous |

**Live effect on real Hub data (my own probe, all three noisy categories):**

| Category | Before → after | Dropped |
|---|---|---|
| physics | 9 → 5 | `modality:3d`, `video`, `video`, `document+image` |
| chemistry | 9 → 6 | 3 × `joey234/mmlu-*` |
| electrical | 9 → 4 | 5 × MMLU/task695 variants |

**Zero false positives.** `camel-ai/physics` (no modality, task present) and
`nvidia/PhysicsNeMo` (no tags at all) were both **kept**, confirming the
keep-on-missing rule holds on live data, not just in fixtures.

## 4. Direction to QAQC

Proceed to independent QAQC with the corrected `tree_audit` invocation above.
Scrutinise in particular:

- **E3 byte-identity** — the risky one. Confirm the unconfigured path preserves
  candidate ids/order/counters and that `discovery_filtered` is absent.
- **E4 keep-on-missing** — reproduce the live case, not just the fixtures.
- **The two pin updates** — confirm they are the only changed assertions.

## 5. Verdict

The deviation is **accepted**. The task is not approved by me yet — independent
QAQC has not run. Coder iteration 1 stands as DONE-pending-QAQC.
