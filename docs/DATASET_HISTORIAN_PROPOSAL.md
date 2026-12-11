# Proposed project: Dataset Historian

**Status: HELD — an idea only, not started, not scheduled.** Owner decision
2026-12-10: *"hold as an idea for now, we need to complete the bulk of the Corpus
first."* Nothing here is planned work. It is recorded so the design thinking is
not lost, and so the dependencies listed in §6 are visible when the time comes.

**Do not begin this project** until the Corpus Architect has approved at least
one real dataset through a real cycle.

Harvester at `ef998ce` (`main`).

---

## 1. The governing constraint

The Historian is **downstream of an approval**. It does not browse the archive
looking for things; it receives datasets the Corpus Architect has decided are
good, and keeps their history.

That ordering matters more than it first appears:

```
Dataset Harvester   gathers, reports mechanical facts
        │
Corpus Architect    judges suitability, APPROVES
        │
Dataset Historian   records the approved dataset and its provenance   ◄── here
        │
downstream training
```

**Approval is the trigger, not a status flag to be discovered later.** The
Historian never decides what is good — it inherits that decision as input.

---

## 2. The problem this exposes

The suite can acquire, judge, and package. It cannot answer, for any given
dataset, **"was this approved, by what decision, and where is the copy?"**

Today the chain stops short of that:

| Layer | What it records | Granularity |
|---|---|---|
| Harvester manifest | per-category counters + per-dataset state rows | dataset, in the state DB |
| Harvester provenance sidecars | revision, checksum, licence, provider | dataset |
| Export gate report | allow / review / blocked per contributor | dataset |
| Release manifest | rows per category per view | **category, not dataset** |

The gap is that **"approved dataset" is not a first-class object anywhere.** The
release manifest knows `python` has 13,422 rows; it does not know *which
datasets* those rows came from, or on what decision. The information exists
across three artefacts — state DB rows, provenance sidecars, export gate entries
— with no single identifier that joins them into an answerable record.

---

## 3. What an approved dataset record would need

To be worth keeping, one record per approved dataset, carrying at minimum:

| Field | Source |
|---|---|
| Dataset identity | provider-qualified id (`huggingface:org/name`, `kaggle:org/name`) |
| Revision | resolved sha / pinned version |
| Rows contributed, per split | harvester state row / manifest |
| Provenance evidence | provenance sidecar (checksum, licence, pin flags) |
| Rights verdict | export gate entry (allowed / reviewed-by / decision ledger) |
| **Approval decision** | Corpus Architect verdict: request id, protocol, timestamp, reason |
| Archive location | where the approved bytes live |
| Supersession | which later approvals/revisions replaced it |

The **approval decision** column is the part only the Corpus Architect can
supply, and it is the reason the Historian must come after it.

---

## 4. What the Historian answers

With that record held, four questions become answerable — each one currently
requiring a manual audit:

1. **"Was this approved?"** — identity → decision, with the full trail.
2. **"What did we approve from source X, and when?"** — per-source history.
3. **"Which datasets are pending, verified, or expired?"** — the deferral
   `status: pending-verification` lifecycle the harvester creates but never
   advances (all five 2026-12-05 deferrals still carry it).
4. **"What changed between two approvals?"** — supersession, which the release
   process currently handles by whole-generation diffs.

---

## 5. Boundaries

- **Not an archive writer.** The harvester owns `--defer-source` /
  `--retire-source` with preserve-before-remove ordering and hash verification.
- **Not a judge.** It inherits the Corpus Architect's verdict.
- **Not a second source of truth for acquisition.** It *derives* from the
  harvester's ledgers and sidecars; it should reference, not duplicate.
- **The approval decision is its only original data.** Everything else is a join
  over existing artefacts.

---

## 6. Dependencies (why it waits)

The Historian is blocked on two things that do not exist yet:

1. **A first-class approval object.** The Corpus Architect's verdict schema
   (`schemas/attempt_record.schema.json`, drafted) records a verdict *per
   attempt*, but not per *dataset within* an attempt. A request can approve some
   datasets and reject others; the record needs to say which.
2. **A stable dataset identity across layers.** The harvester uses
   provider-qualified ids in provenance and state; the release manifest loses
   that granularity. The Historian needs one key that survives from acquisition
   to release.

**Neither is a fault** — they are choices that were never forced until now.
Building the Historian forces them, which is part of its value.

---

## 7. Open questions

1. **Per-dataset verdict granularity** — does the Corpus Architect approve a
   *request* or each *dataset* within it? This decides the record key.
2. **Read-only or lifecycle owner?** Advancing `pending-verification` needs a
   write. Either the Historian owns that narrow transition, or the harvester
   gains a `--verify-deferral` lever and the Historian stays a strict reader.
3. **Where it lives** — its own repo, or a module of the private
   `Dataset-Harvester-Operations` (which already holds the release archive).
4. **Retention** — archive records are kept indefinitely today. Who sets expiry?
5. **Lessons learned** — is this the Historian's job, or a view over its records?

---

## 8. Recommendation

**Worth building, and correctly ordered after the Corpus Architect.** The
constraint you set is the right one: approving a dataset is a decision that
should be *recorded once, where it was made*, and kept where it can be found.
The Historian is that store.

**HELD (owner, 2026-12-10).** Not scheduled. The immediate work is the Corpus
Architect and the bulk of the corpus; this document exists so the reasoning
survives until then.

When it resumes, the ordering rule stands: **do not start it until the Corpus
Architect has approved at least one dataset.** Verdict granularity (§7.1) cannot
be settled on paper — it will be obvious the first time a real request approves
some datasets and rejects others — and the record shape should be drawn from a
real approved dataset rather than imagined.

**One cheap step remains applicable now**, if ever convenient while building the
Corpus Architect: have its verdict record name the datasets it approved, per
request. That closes the "approval is not an object" gap at the cost of a field.

---

## 9. Evidence

- Release manifest structure (category/view granularity, no dataset key):
  `DatasetHarvester_Ops\release\R-2026-12-05\MANIFEST.json`
- Ledger shapes and live deferral rows (`pending-verification` on all five):
  `candidate\frozen_harvester_state_v10.db`
- Provenance sidecar fields: `candidate\harvested_datasets\*\deferred\*.provenance.json`
- CLI surface (write levers + `--list-deadletters` only, no archive query):
  `python gemma_dataset_harvester.py --help`
- The manual equivalent this would replace:
  `qa_qc/reports/OUTSTANDING_ITEMS_2026-12-05.md`
