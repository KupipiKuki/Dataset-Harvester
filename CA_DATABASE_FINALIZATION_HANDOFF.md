# Database Finalization Handoff

**Status:** Proposed agreement for owner approval and independent review  
**Baseline:** Corpus Architect `ced76ba` (v0.7.0), Dataset Harvester `e6daa72` (v0.10.0-exec1c). Local checkouts were clean at these revisions.  
**Scope:** Project Architect → Corpus Architect → Dataset Harvester, through a private/internal Python candidate and a recorded downstream disposition.

## 1. System architecture

Solid arrows show the implemented Corpus Architect–Harvester exchange and the Harvester’s data paths. Dashed arrows show the upstream contract and the proposed lifecycle, policy and release wiring. The Project Architect is an external caller in the current contract. This review found no implementation of that caller and no verified upstream-to-training run in the reviewed repositories.

```mermaid
flowchart TB
    PA["Project Architect"]
    CA["Corpus Architect"]
    DH["Dataset Harvester"]
    PA -. "Versioned request and authorized retries" .-> CA
    CA -. "Attempt record and approved contributors" .-> PA
    CA -->|"Separate CLI invocations"| DH
    DH -->|"Manifest, provenance, views, export report"| CA

    subgraph State["State and policy"]
        CAState["Request and attempt records"]
        HVState[("Attempt SQLite DB")]
        Policy["Private license decisions"]
    end

    CA --> CAState
    DH --> HVState
    Policy -. "Authorized decisions through Harvester CLI" .-> DH
    PA -. "Request status and final decision" .-> CAState
    PA -. "Release decision and frozen package" .-> Downstream["Training intake or archive"]
```

The Harvester reads provider datasets, invokes the configured schema-classification model, and can execute Python I/O-pair verification. The initial deployment proposal uses WSL2 + bubblewrap for that verifier. Corpus Architect’s separate advisory judge consumes bounded samples of finalized views when configured. The live stub validated the wire contract. Real-model suitability quality remains unverified and is outside the database completion gate unless the owner makes it a release dependency. [System contract](https://github.com/KupipiKuki/Corpus-Architect/blob/ced76ba/docs/CONTRACT.md#2-topology) · [Live E2E evidence](https://github.com/KupipiKuki/Corpus-Architect/blob/ced76ba/qa_qc/reports/LIVE-E2E-V2_2026-12-15.md)

## 2. Database agreement for approval

| Boundary | Authority and identity | Read/write agreement |
|---|---|---|
| Project request and disposition | Project Architect owns the requirement, acceptance criteria, authorization to continue, and final `submit` or `return-for-archival`. Correlate by `request_id` and authoritative attempt number. | Caller sends a schema-valid `harvest_request`. Record decisions with actor, UTC timestamp, reason and the exact attempt/package reference. Submission requires a passing attempt and at least one approved contributor. |
| Request lifecycle and attempt records | Corpus Architect owns orchestration records. Use `(request_id, attempt)` as the logical execution key. The validated attempt record is authoritative for that attempt. Lessons and invocation logs are evidence. | Keep an explicit request-level status independent of Harvester tombstones. Seal completed attempts. An identical retry returns or recovers the same attempt. A conflicting payload for that key is refused. Caller authorization is required for another attempt. |
| Harvest execution state | Dataset Harvester owns SQLite schema 11 at the reviewed baseline, indexing and split ownership within each database, its run lock, and its request tombstones. | Keep the attempt DB and its output root paired and isolated. Use supported Harvester CLI calls for state changes. Corpus Architect and Project Architect consume structured artifacts. Harvester owns migrations and compatibility checks. Production requalification uses a consistent copy of production state and files. |
| Source license decisions | Owner approves policy scope. The Harvester executes it using `license_decisions` keyed by `(dataset_id, category, sha)`. | Transfer only owner-authorized decisions into the exact target DB using `--decide-license`. Require a concrete revision for this rollout, reviewer identity and rationale, and a reference to the decision evidence. The current table stores the latest decision per key. Retain a frozen policy snapshot and application receipt for audit history. |
| Source split decisions | Harvester owns split eligibility. `split_role_decisions` is keyed by `(dataset_id, split)`. | Preserve the separate review workflow and the held-out split veto. A license decision does not grant split eligibility. This rollout carries only the F6 license decisions. |
| Release package | Harvester staging/provenance supports the materialized views. Corpus Architect supplies contributor approvals. Project Architect owns disposition. | Bind the submitted package to request and attempt, exact contributor revisions, effective policy snapshot, manifest, export report and view hashes. A release assembled across attempts needs a single candidate assembled and checked by Harvester so split ownership and deduplication cover the merged corpus. |

The existing export gate uses `allow` without a private/public scope field in the database key. Apply private F6 decisions only to the isolated private/internal target and carry that scope in the decision evidence and package. Public promotion is a separate owner decision under the recorded F6 policy. The approved deployment must enforce the destination boundary. [Harvester decision schema and setter](https://github.com/KupipiKuki/Dataset-Harvester/blob/e6daa72/gemma_dataset_harvester.py#L1296-L1340) · [F6 owner decision](https://github.com/KupipiKuki/Dataset-Harvester/blob/e6daa72/qa_qc/cycle_log.md#L707-L710) · [Canonical request and return contract](https://github.com/KupipiKuki/Corpus-Architect/blob/ced76ba/docs/HARVEST_HANDOFF.md)

## 3. Gaps to close

| Gap | Verified baseline | Required closure and owner |
|---|---|---|
| **G1. F6 decisions never reach the CA attempt DB automatically** | CA generates a distinct state DB for every attempt and currently executes harvest → export-check → evaluate. Both live passing attempts had four `REVIEW / LICENSE_MISSING` contributors and zero approved datasets. | **Harvester + CA.** Approve an operator-provided, versioned policy snapshot containing explicit reviewed keys. Apply it via Harvester CLI after contributor discovery and before the export report used by CA. Record successful application to the exact DB and report. Absence or mismatch remains unresolved. A conflicting or partially applied required snapshot blocks finalization until reconciled. |
| **G2. Request and attempt lifecycles are conflated** | Read-only inspection of the live SQLite files for `REQ-2026-12-15-002` found the request tombstone in attempts 1 and 3, and an empty table in attempt 4. The earlier markers survived the terminal attempt. CA currently permits existing attempt directories and writes records and lessons in separate operations. | **CA + Project Architect.** Record request-level status and close/abandon requests there. Explicitly define attempt tombstones as local markers. Record historical open markers in the reconciliation receipt and close them only via Harvester’s supported path when required by the approved retention policy. Add recovery behavior for retries, interrupted finalization and duplicate invocations so the same attempt cannot publish twice. Update the wrapper design language to describe both lifecycles. |
| **G3. Upstream handoff and final disposition need a real caller** | The canonical schemas cover request/attempt and optional `architect_decision`. The reviewed CA CLI has no command that persists the Project Architect’s disposition or dispatches training/archive. | **Project Architect + CA.** Name the caller and owner of final decision persistence. Approve the transport and correlation fields, validate the existing decision semantics, and show one trace from real caller request to returned attempt and acknowledged submit/archive. |
| **G4. Whole-view release needs an explicit gate** | CA can return `pass-to-architect` with empty approvals. An approved list alone also does not remove rows from materialized views. The live report demonstrated route completion with export-check exit 3. | **Harvester + release operator.** Release only a frozen package whose full intended views pass export-check with exit 0 and reconcile to reviewed contributors and nonempty counts. Use Harvester to build and check any selected subset. Check split integrity across the exact submitted package. |
| **G5. Evidence, locking and rollback need an operating rule** | Each Harvester state DB has its own lock. The CA-generated YAML can contain the configured harvest API key. CA writes the attempt record, lessons, and invocation log separately. | **Operator + CA.** Serialize work on the same logical attempt, define the durable completion point and recovery checkpoints, redact configuration before archiving, and record frozen evidence. Back up and restore SQLite state and its corresponding output/provenance generation together. |

[Attempt directory and CLI sequence](https://github.com/KupipiKuki/Corpus-Architect/blob/ced76ba/corpus_architect/loop.py#L188-L242) · [Attempt record and terminal cleanup](https://github.com/KupipiKuki/Corpus-Architect/blob/ced76ba/corpus_architect/loop.py#L355-L392) · [Generated config paths and credentials](https://github.com/KupipiKuki/Corpus-Architect/blob/ced76ba/corpus_architect/configgen.py#L129-L151) · [Harvester production requalification handoff](https://github.com/KupipiKuki/Dataset-Harvester/blob/e6daa72/handoffs/PRODUCTION_REQUALIFICATION_operator_handoff.md)

## 4. Finalization sequence

1. **Owner approves the agreement.** Confirm the Project Architect caller and final disposition owner, approve request and attempt lifecycle semantics, and approve the private/internal target, policy snapshot owner and destination. Approve the initial verifier scope as `python` only and set `GEMMA_EXEC1C_BACKEND=wsl2` in that job’s environment. The current binary default remains `process` in the proposed deployment design. A missing or failing WSL2 deployment preflight blocks this job.
2. **Harvester and CA implement the approved boundary.** Inventory the actual candidate contributors by dataset, category and concrete upstream revision. Match against the six named sources covered by the F6 ruling. Extend the orchestration with a controlled pre-export policy application phase. Leave unknown revisions and additional family matches for owner review. Record per-key outcomes, the target workspace, and the pinned policy snapshot. Then run export-check and let CA evaluate that exact report. Resolve lifecycle and disposition persistence per G2 and G3.
3. **QAQC exercises success, failure and recovery.** Verify exact-match `allow`, missing and changed revision, extra source, explicit `block`, and independent provenance and held-out vetoes. Verify isolation from a second attempt and production state, partial policy replay, interrupted close, duplicate and conflicting requests, and the at/past-cap boundary. Exercise `pass-to-architect` with zero approvals, a mixed view that still has a unresolved contributor, and a successful nonempty private candidate. Demonstrate both a recorded submit and a return-for-archival disposition without duplicate delivery. Verify redaction, hashes and backup/restore on a disposable workspace.
4. **Independent auditor and owner close in order.** Use the established independent model-family review. Provide both pinned commits, schema and contract revisions, a sanitized policy snapshot and application receipt, the live trace, attempt records and lifecycle reconciliation, export and package evidence, and the rollback reference. The owner records agreement acceptance and any later promotion decision separately.

### Completion evidence

| Acceptance check | Expected witness |
|---|---|
| Correct policy at export | Report changes matched F6 contributor keys to `ALLOWED / DECISION_ALLOW` in the targeted private workspace. A different revision, unrelated source, or independent mechanical veto cannot enter the submitted package. |
| Correct lifecycle | A non-terminal attempt stays continuable. A terminal attempt closes the authoritative request. Historical attempt markers and interrupted work reconcile deterministically. Identical retries preserve one completion and one disposition. |
| Correct downstream package | Full intended views yield export-check exit 0, zero unresolved contributors or view failures, nonempty counts, exact approved contributor and hash reconciliation, and verified destination scope. |
| End-to-end agreement | One real Project Architect invocation returns a validated CA record and produces an acknowledged disposition tied to the frozen package. Record implementation, QAQC and independent audit approvals. |

### Owner sign-off record

| Decision | Status |
|---|---|
| Database ownership, policy snapshot and application phase | Proposed |
| Request lifecycle authority and Project Architect caller/disposition | Open |
| Python-only private/internal opt-in, WSL2 deployment and candidate destination | Open |
| Independent review and private promotion | Pending proof |

No runtime state or source code was changed in preparing this handoff.
