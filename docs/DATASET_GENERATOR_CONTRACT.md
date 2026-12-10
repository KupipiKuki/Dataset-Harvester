# The Dataset Generator — anticipated role, assumptions, and constraints

**Status: ANTICIPATED, NOT BUILT. SEPARATE PROJECT.** This records the
assumptions behind a future **Dataset Generator** so they are not lost while the
interim and the harvester evolve independently. Nothing here is implemented; it
is a living design expectation, revised as the surrounding projects firm up.

Companion document: `docs/INTERIM_TASK_ARCHITECT_CONTRACT.md` (the intelligence
layer above the harvester). This document is about a sibling capability, not a
harvester feature.

Last revised: 2026-12-08.

---

## 1. Why a separate project (and not a harvester feature)

**Decision (owner, 2026-12-08): the harvester stays acquisition-only.** It
gathers and reports; it does not generate. Generation is a distinct capability
with a distinct trust model (model-authored data instead of sourced data), so it
is scoped as its own project rather than folded into the harvester or the
harvester's pipeline.

The harvester's entire value is that its corpus is *sourced and mechanically
verifiable* — licence-checked, deduplicated, split-clean, provenance-stamped.
Mixing generated rows into that surface would blur exactly the guarantee the
harvester exists to provide.

---

## 2. The trigger: demand-driven, last resort

Generation is **not** a routine pipeline step. It is invoked only when the
**project architect** — whether an SSM or an LLM — determines that:

1. a project goal requires a **specialist** that does not yet exist, and
2. **no existing specialist covers it**, and
3. **no harvestable dataset** for that domain can be found (the harvester and
   interim have been tried first and come back exhausted).

Only under all three does generation become the path. This makes the generator
**downstream of the harvester and the interim**, never parallel to them.

```
Project Architect  →  "need a specialist for X; nothing existing, nothing to harvest"
        │
        ▼
Interim (task architect)  →  harvest attempt via the harvester  →  exhausted?
        │                                                        │ yes
        │                                                        ▼
        │                                          Dataset Generator (this project)
        │                                            proposes a corpus for X
        │                                                        │
        ▼                                                        ▼
   ADMISSION GATE  (a different mechanism than the generator)  ◄─┘
        │ pass → train specialist → verify on held-out → accept
        │ fail → record in lessons-learned → DO NOT train
```

---

## 3. What success means (and what it does not)

Success is **not** "the generator produced rows." Success is:

> A trained specialist for the previously-uncovered domain passes verification
> on a gate the generator never saw.

Row count, fluency, or self-consistency are **not** success measures. The unit
of success is an **accepted specialist**, not a corpus.

---

## 4. Central risk: self-confirmation, and the asymmetric gate

The failure mode that makes naive dataset generation dangerous:

> A model generates training data for a specialist, and the same model class
> judges that data. The specialist learns the generator's idiosyncrasies,
> scores well on its own generated distribution, and fails on real tasks — while
> looking like a success throughout.

The only sound design is **asymmetric verification**:

- the **generator proposes** candidates;
- the **admission gate judges**, using a *different mechanism* from the
  generator:
  - deterministic checks where they exist (execution, parsing, type probes,
    schema conformance);
  - **held-out evaluation** the generator never saw, where they do not;
  - human spot-check for domains where neither is available;
- the **specialist is accepted** only on that gate's verdict, never on the
  generator's own confidence or the generated corpus's internal statistics.

**Build the admission gate first, the generator second.** A generator without a
gate is the one component in this suite that could silently corrupt the corpus.

---

## 5. Two regimes (they are different projects' worth of work)

The scope depends on whether the target domain has a deterministic verifier.
This is the fork the owner must resolve per request, not once globally.

### 5.1 Verifier-present domains (code, SQL, config, math, structured)
- Existing deterministic verifiers can gate output directly.
- The generator is comparatively cheap and safe: seed → generate → execute-check
  → keep.
- Closest in spirit to the platform's existing `data_pipeline` corpus builders.

### 5.2 Verifier-absent domains (prose, documentation, PM/SE judgement)
- No deterministic check exists — **that is often why the domain had no
  harvestable dataset in the first place**.
- The generator cannot be gated mechanically; the admission gate must be
  held-out evaluation and/or human review.
- This is a much larger, riskier project: you are not only generating data, you
  are **bootstrapping a verifier**, and the interim's QAQC becomes load-bearing.

**Open question (owner):** which regime dominates? The answer sets the size of
this project. Default position recorded here: **do not conflate them** — a
verifier-present generator may be a small mode; a verifier-absent one is a
research-grade admission-gate problem first.

---

## 6. Assumptions carried forward

Recorded so they can be tested and revised, not treated as settled:

1. **Generation is last-resort.** Sourcing (harvester) is tried before generation.
2. **The generator is a worker, not a judge.** It proposes; the interim owns the
   admission decision (consistent with the interim being the intelligence layer).
3. **Generated data carries provenance distinct from sourced data.** Every row
   records generator model/version, seed lineage (if any), and gate outcome, so
   a bad generator can be retired wholesale — mirroring the harvester's ledger
   discipline.
4. **Contamination guard is mandatory.** Generated rows must be checked against
   the evaluation holdout before admission; a specialist must never be evaluated
   on data its generator produced.
5. **The harvester remains acquisition-only.** No generation surface is added to
   it.
6. **Admission gate precedes generator.** No generation capability ships without
   a gate that can independently reject its output.

---

## 7. What it would consume from the existing suite

If built, the generator would likely lean on:

- **the harvester's corpus as seeds** (verified, deduplicated, provenance-stamped
  records) rather than inventing from nothing;
- **the platform's deterministic verifiers** (`LLM_to_NCM_Platform`'s
  `runtime/engine/verifiers.py` family) as the mechanical half of the gate;
- **the interim's QAQC protocol** as the judgement half, for verifier-absent
  domains;
- **the lessons-learned record** (see the interim contract) to capture every
  rejected generation and its reason.

It would **not** write back into the harvester's staging, state DB, or export
gate; its output is a separate corpus with its own provenance.

---

## 8. Open questions (resolve when this project starts)

1. **Regime split** — verifier-present, verifier-absent, or both? (Sets size.)
2. **Gate design for verifier-absent domains** — held-out benchmark? human
   review? both? Who owns it?
3. **Seed policy** — always seed from harvested data, or allow cold-start from a
   spec only?
4. **Provenance schema** — what must a generated row record so a specialist's
   training set is forever traceable to its generator?
5. **Retirement** — when a generator is found harmful, how is its entire
   output-lineage quarantined from the corpus?
6. **Human-in-the-loop threshold** — how many generated rows need human review
   before a specialist is trusted?
7. **Ownership** — is the generator its own repo (this project), the platform's
   `data_pipeline`, or a new sibling? Current assumption: **its own project**,
   owned separately from the harvester.

---

## 9. Relationship to the other living documents

| Document | Layer | Relationship |
|---|---|---|
| `KAGGLE_IMPLEMENTATION_PLAN.md` | harvester sources | independent; no dependency on generation |
| `docs/INTERIM_TASK_ARCHITECT_CONTRACT.md` | intelligence layer above harvester | the interim *invokes* the generator when sourcing is exhausted; owns the admission decision |
| `docs/DATASET_GENERATOR_CONTRACT.md` (this) | sibling capability | proposes corpora for uncovered domains; gated by a mechanism it does not control |

When the interim's handoff schema firms up (see the interim contract §6), a
generator request should reuse the same request identity and provenance
discipline — so the lessons-learned record covers both sourced and generated
data uniformly.
