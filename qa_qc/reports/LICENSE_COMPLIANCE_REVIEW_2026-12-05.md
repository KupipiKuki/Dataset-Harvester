# License / compliance review — R-2026-12-05

## 1. Scope

Read-only review of the 90-source release inventory's license metadata and the owner's
recorded decisions. Inputs: `release/R-2026-12-05/metadata/sources.json`,
`metadata/exclusions.json`, `candidate/license_decisions`, `split_role_decisions`, and the
release `LICENSES.md`. This is not legal advice; it identifies the decision points for the
owner before publication.

## 2. Inventory

| License | Sources | Notes |
| --- | ---: | --- |
| `apache-2.0` | 10 | permissive; notice/attribution |
| `mit` | 15 | permissive; notice |
| `cc-by-4.0` | 5 | attribution required |
| `cc-by-sa-4.0` | 1 | attribution + share-alike |
| `cc0-1.0` | 1 | public-domain dedication |
| **missing** | **53** | no explicit license; owner policy allows with warning |
| `other` | 5 | custom terms; owner allowlist entry `other` |
| **total** | **90** | 58 `DECISION_ALLOW` + 32 `POLICY_RESOLVED` |

The 58 decisions are revision-scoped, reviewer **Jason Cheers (operator, owner)**,
2026-12-04; 53 missing-license + 5 custom `other`. One split-role allow
(`voynow/python-repos-metadata-and-code`, `filedata`). NC/ND licenses are excluded by
policy.

Custom `other` sources: `summykai/chemistry-sft-ultra`,
`Bteles63/Electrical-engineering`, `STEM-AI-mtl/Electrical-engineering`,
`Ur-Origin/aliothpress-python-cms-source-code`,
`gonglinyuan/code_search_net_python_tokenized`.

## 3. Risk reading

- **Missing license (53/90)** is the dominant compliance exposure. The owner policy
  (`license_missing_policy: allow`, 2026-11-29) accepts it with a warning; this is an
  informed owner risk, not an unresolved process defect. Public redistribution of those 53
  sources should have a legal/sign-off decision; internal or private distribution carries
  the accepted policy risk.
- **Custom `other` (5)** needs per-source terms review for redistribution; the owner
  allowlist accepted them.
- **CC-BY (5) and CC-BY-SA (1)** require attribution; the share-alike source can impose
  share-alike obligations on adaptations. The package's `LICENSES.md` + `sources.json`
  provide the attribution inventory.
- **Apache/MIT (25)** require notices; the package includes the code `LICENSE` and the
  per-source inventory.
- The code is Apache-2.0. The corpus is a compilation; per-source terms remain in force.

## 4. Recommendations

1. **Private/internal publication is the lowest-risk path** for this exact generation: the
   package already carries the per-source inventory, decisions, and `LICENSES.md`.
2. If **public corpus publication** is intended, obtain owner/legal sign-off for the 53
   missing-license and 5 custom sources before upload, or produce a license-filtered
   generation (which would change the corpus and require a new approval — not recommended
   for the already-approved 29,337-row generation).
3. A **public code-only release** (Apache-2.0 repository + the release record) does not
   distribute the corpus and is low-risk.
4. Preserve `sources.json` with any redistribution; it is the attribution/decision record.

## 5. Owner decision

Choose the publication class (private artifact / public code-only / public corpus) and, for
public corpus, record the legal sign-off for the missing/custom sources. The corpus itself
does not need rework for the internal/private path.

## 6. Evidence

- `release/R-2026-12-05/metadata/sources.json` (90 sources, `license_counts`)
- `release/R-2026-12-05/LICENSES.md`
- `candidate/license_decisions` (58), `split_role_decisions` (1)
- `PRODUCTION_REQUALIFICATION_operator_report.md` §3; `PROMOTION_RULING_2026-12-05.md`