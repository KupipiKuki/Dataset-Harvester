# The Interim (Task Architect) — anticipated contract and requirements

> **Renamed and moved (2026-12-09).** This layer is now the **Corpus Architect**,
> and its canonical contract lives in its own repository:
> [`KupipiKuki/Corpus-Architect`](https://github.com/KupipiKuki/Corpus-Architect)
> (`docs/CONTRACT.md` and `docs/HARVEST_HANDOFF.md`).
>
> This document is kept as **historical context** — it records how the layer was
> reasoned about inside the harvester repo. **Do not treat it as current**: the
> Corpus Architect repo supersedes it, and the term "interim" is retired.

**Status: ANTICIPATED, NOT BUILT.** This document is a living expectation
reference for the layer that will sit between the project architect and the
harvester. Nothing here is implemented yet; it records what the harvester
already provides, what the interim is expected to do, and where the two meet.
Revise it freely as the interim's design firms up — it is a working
requirement, not a specification of record.

Last revised: 2026-12-07.

---

## 1. Purpose

The project architect states a **need** (e.g. "a cluster needs specialists in
technical documentation"). Today nothing translates that need into a concrete,
harvestable request, and nothing judges what comes back. The **interim** (also
called the task architect) fills both roles:

1. turn a project-architect requirement into a **harvester handoff**;
2. define the **QAQC protocol** that will judge the returned data;
3. run that QAQC over what the harvester returns;
4. **audit** the verdict — accept, refine the category, or request more;
5. repeat until the requirement is met, the source space is exhausted, or a
   maximum attempt count is reached;
6. route the outcomes: good sets downstream, unused sets to a categorised
   archive, and everything to a lessons-learned record.

The interim is the **intelligence layer**. The harvester is a **mechanical
worker**: it gathers and reports; it does not decide whether data is good.

---

## 2. Topology and who calls whom

```
Project Architect (agent)
   │  requirements + handoff
   ▼
Interim / Task Architect (agent)          ← intelligence: plans, judges, routes
   │  builds harvester handoff
   │  runs QAQC over returned data
   │  audits → refine / request more / accept
   ▼
Harvester (agent, invoked BY the interim)  ← mechanical: gathers, reports
   │  handoff contract carried in ITS instructions
   │  no suitability judgement
   ▲
   └──── interim QAQC verdicts → recorded against the request → may re-invoke
```

- The **project architect is an agent** that invokes the interim.
- The **interim is an agent** that invokes the harvester.
- The **harvester is an agent** invoked by the interim. For the first version it
  **wraps the existing CLI** (see §7) — it does not yet expose a first-class
  request entry point.
- The harvester's **handoff contract lives in the harvester agent's
  instructions**, not in a negotiated protocol. The interim calls it with a
  request that conforms to that contract.

---

## 3. What the harvester already provides (facts, not aspiration)

The interim should assume it can rely on these today. Each is verified by the
test suite (see the cycle log).

| Capability | Where it lives | What the interim gets |
|---|---|---|
| Category-driven harvest | `categories.yaml` → `run()` | per-category staging, train/eval splits, quarantine |
| Single-category scope | `--category NAME` | harvest just one category per call |
| Versioned staging + compaction | state DB + `staging/` | idempotent re-harvest; same version ⇒ no duplicate rows |
| Content dedup, split-safe | `content_index` / `content_category` | no double entry, no train/eval leak |
| Per-(dataset, revision) provenance | `*.provenance.json` sidecars | dataset id, revision, split, checksums, pin evidence |
| Run manifest | `harvest_manifest.json` | per-category counters, per-dataset entries, discovery errors |
| Export gate | `--export-check` | license/split/provenance verdicts; blocks what it must |
| License policy | allowlist + missing-policy + decision ledger | mechanical licence permission, recorded |
| Kaggle pinned reads | `--kaggle-config` | explicit `owner/dataset` @ version + file, no search |
| Cross-provider attribution | `duplicate_sources`, `duplicate_of_provider` | who owned content already seen (unique yield vs mirror) |
| Exhaustion signalling | per-dataset statuses, `discovery_errors` | whether a category is out of data (fact, not guess) |
| Operator levers | `--recover`, `--retire-source`, `--defer-source`, `--duplicate-report` | corrective actions with recorded rationale |

**What the harvester does *not* do — by design:** decide a dataset is
"good". Its verifiers check only *mechanical* properties (does code parse/run,
is licence permitted, is the split clean, is it fresh, does it match the
requested shape). Content suitability is the **interim's** call.

---

## 4. The interim's responsibilities (in order)

### 4.1 Receive and interpret the requirement
Take the project architect's requirement and handoff. Identify: the target
domain, the expected data shape (code / QA / prose / tabular), the quality
bar, and the stopping conditions (target volume, attempt cap).

### 4.2 Build the harvester handoff
Produce a request the harvester's contract accepts. Minimum content:

- **request identity** — a name/ID so the return can be matched to the ask;
- **category(ies)** to harvest and their shape (`modality`, `seq_len`,
  `verifier`);
- **sources** allowed (Hugging Face by default; Kaggle pinned reads via
  `--kaggle-config` when appropriate);
- **limits** — top-k, max samples per dataset, attempt cap;
- **licence policy** — allowlist and missing-licence behaviour;
- **acceptance expectation** — what "good enough" means for this request, in
  terms the QAQC protocol can test.

### 4.3 Establish the QAQC protocol
Declare, before harvesting, how returned data will be judged. At minimum: the
mechanical checks the harvester already enforces (so they are not re-litigated)
*plus* the suitability checks only the interim can make (relevance, quality of
prose/code, coverage of the requirement). The protocol should be recorded with
the request so a later reader can see why a set was accepted or rejected.

### 4.4 Invoke the harvester, then judge
Call the harvester with the handoff; receive the datasets and their provenance;
run the QAQC protocol over them. The judgement is **recorded against the
request** — this is the point the architect asked to capture: the decision on
whether data is good is stored, not implicit.

### 4.5 Audit and iterate
On the verdict:

- **accept** — route forward;
- **refine** — a more precise category (narrower query, different source,
  tighter shape);
- **request more** — same category, deeper (higher top-k, more attempts).

Repeat until met, **source-exhausted** (the harvester reports it plainly), or
**attempt cap** reached. Each iteration's request, verdict and outcome is
retained.

**On exhaustion (recorded 2026-12-08):** a source-exhausted request does not by
itself end the goal. The interim may escalate to the **Dataset Generator**
(`docs/DATASET_GENERATOR_CONTRACT.md`) to propose a corpus for a domain that has
none — but the interim owns the **admission decision** on generated data, exactly
as it owns QAQC on harvested data. The generator proposes; the interim judges.

### 4.6 Route the outcomes
- **good sets** → downstream (training);
- **unused / processed sets** → a categorised **archive** for future use
  (the harvester already supports deferral/retirement with rationale; the
  archive here is the interim's organising layer over "processed" data);
- **everything** → a **lessons-learned** record (what was asked, what came
  back, what was accepted, why anything was rejected).

---

## 5. Mechanisms the interim will need that do not exist yet

Called out plainly so the gap is on record. None of these are harvester gaps
except where noted.

1. **Request identity and persistence** — a stored object per request: the ask,
   the handoff, the QAQC protocol, every returned package, and every verdict.
   *Harvester side:* currently invoked by CLI; the interim must mint an identity
   and keep the mapping itself (see §7).
2. **Verdict write-back** — the decision on suitability stored against the
   request. *Harvester side:* the licence/split decision ledgers exist; a
   general "suitability verdict" is the interim's record, not the harvester's.
3. **Lessons-learned capture** — a structured record of each loop. No harvester
   component produces this; it is the interim's aggregation.
4. **Archive categorisation** — the "processed" archive needs an organising
   scheme (by domain, by reason for non-use, by source). *Harvester side:*
   `--defer-source` / `--retire-source` already preserve data with rationale;
   the interim decides the taxonomy.
5. **Harvester agent definition** — the agent whose instructions carry the
   handoff contract. Not written yet (see §6).
6. **Prose / documentation verification** — if a future requirement calls for
   documentation-style specialists, the mechanical verifiers in the harvester are
   `passthrough` for such content. The interim's QAQC must then carry the
   quality bar; the harvester cannot. This is by design (§3) but it must be an
   explicit interim responsibility, not a silent omission.

---

## 6. The harvester handoff contract (as carried by the harvester agent)

To be finalised alongside the agent definition. The shape the CLI can drive
today (v1 = CLI wrapper):

```
request.json  (conceptual — the interim mints this)
{
  "request_id":   "<stable id>",
  "category":     "<single category name>",
  "shape":        { "modality": "...", "seq_len": 256, "verifier": "..." },
  "sources":      { "huggingface": true, "kaggle_pins": [ ... ] | null },
  "limits":       { "top_k": 20, "max_samples_per_dataset": 500 },
  "license":      { "allowlist": [ ... ], "missing_policy": "allow" | "block" },
  "output":       { "dir": "<request-scoped output dir>", "state_db": "<request-scoped db>" }
}
```

The harvester agent translates this into a generated `categories.yaml`
(+ `--kaggle-config`) and invokes:

```
python gemma_dataset_harvester.py --config <generated> [--kaggle-config <pins>] [--category <name>]
```

and returns:

- the generated config (so the ask is reproducible),
- the **manifest** (`harvest_manifest.json`),
- the **staging tree** and **provenance sidecars**,
- the **export-gate report** (`--export-check`),
- and an explicit **exhaustion/discovery-error summary**.

This return is the QAQC-ready package.

---

## 7. Decision: the harvester wraps the CLI (v1)

Some details of the interim's handoff are still being finalised. Building a
first-class request entry point now would mean designing to a guess. So the
first harvester agent **wraps the existing CLI**: it translates a handoff into
generated config files and calls `run()`. This reuses the battle-tested path
(discovery, dedup, split integrity, provenance, export gate) unchanged.

**Promote later.** Once the interim's real handoff schema is known, a
first-class `harvest --request request.json` entry point can be built that
stores the request, keys verdicts to it, and feeds lessons-learned directly.
Until then the interim keeps the request→package mapping on its side.

---

## 8. Invariants the interim must respect

- **The harvester is not dumb about correctness.** It will refuse to export
  what is mis-licensed, split-leaking, or unpinned. The interim's acceptance
  cannot override those; it can only add *stricter* suitability checks.
- **Idempotency.** Re-issuing the same request against the same versions must
  not duplicate rows. The staging/compaction design guarantees this; the
  interim may exploit it freely when retrying.
- **Recorded decisions.** Every accept / refine / reject that shapes the corpus
  must be attributable (who/what/why), mirroring the harvester's own ledger
  discipline.
- **Bounded effort.** Every loop has an attempt cap and a source-exhaustion
  stop; neither loops forever on an impossible category.

---

## 9. Open questions (to resolve as the interim is built)

1. What is the **canonical handoff schema**, and who owns it — the interim or a
   shared contract document?
2. Where does **request state** live — the harvester's DB, the interim's own
   store, or both?
3. What does "**good enough**" mean numerically per requirement (rows, coverage,
   pass rate), and who sets it?
4. How are **archived unused sets** re-admitted later, and under what identity?
5. Does the lessons-learned record feed back into category selection (a
   feedback loop), or is it reference only?
6. If prose verification is needed, is it implemented as a harvester verifier
   (mechanical, e.g. format conformance) or entirely in the interim's QAQC
   (judgement)? Current default: **entirely in the interim**.

---

## 10. Relationship to the harvester plan

`KAGGLE_IMPLEMENTATION_PLAN.md` is a living outline of *source* work within the
harvester. This document is the living outline of the *layer above* the
harvester. They are independent: the harvester can gain sources without the
interim, and the interim's requirements do not presuppose any particular source.
Where they meet is §6's handoff contract — keep the two aligned when either
changes.

The **Dataset Generator** (`docs/DATASET_GENERATOR_CONTRACT.md`) is a sibling
capability, not part of the harvester. This interim invokes it only when a
requirement cannot be met from sources, and owns the admission decision on
whatever it generates.
