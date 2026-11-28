# QA/QC Report — MICRO-1 (owner-mandated license allowlist narrowing)

- Scope: policy **data** only, on top of the R-8/R-9 machinery already verified. HEAD `a617432` (R-9 committed); tree DIRTY with exactly 3 files.
- Owner decision (cycle_log, 2026-11-27): narrow the default allowlist — exclude NC/ND out of the box; keep attribution (`cc-by`) and share-alike (`cc-by-sa`).
- Verifier: DeepSeek V4.1 Flash 1017 (no source/test edits). This is the final gate before commit (no separate audit pass).

## Verdict summary

| Gate | Result |
|---|---|
| Scope: exactly 3 files | **PASS** — `gemma_dataset_harvester.py` (1 hunk), `categories.yaml`, `tests/test_remediation_r8.py` (5 hunks = 2 adapted tests + 1 new) |
| Byte-identity of everything else (r1–r5, r7, **r9**, `test_harvester.py`, probes, `requirements.txt`) | **PASS** — empty diffs |
| Harvester diff is constant + comment only (no logic) | **PASS** — single hunk at `DEFAULT_LICENSE_ALLOWLIST`; removed lines are the old comment and `"cc-by*",` only |
| YAML diff is the allowlist + comments only | **PASS** |
| Composition / parity (order-exact) | **PASS** — 12 entries identical in module and yaml |
| Matching matrix (NC/ND blocked, CC-BY/SA allowed, unchanged rows, case) | **PASS** — 28-case matrix |
| Default-config end-to-end | **PASS** — NC → `LICENSE_BLOCKED` with 0 LLM / 0 loader; CC-BY-SA-4.0 and CC-BY-4.0 → `HARVESTED` |
| Adaptations ratified | **RATIFIED** — old pins contradicted the mandate; new pins are exact-set and stronger |
| Battery | **PASS** — 246 passed; pyflakes 0; probes 2/13 no flips; r9 shipped-yaml validator canary green |
| Coder claims | **Accurate**, one stale test comment flagged |

**Overall: PASS.**

## 1. Scope and diffs

```
> git status --porcelain
 M categories.yaml
 M gemma_dataset_harvester.py
 M tests/test_remediation_r8.py

> git diff --stat a617432
 categories.yaml              | 13 +++++++---
 gemma_dataset_harvester.py   | 21 +++++++++++-----
 tests/test_remediation_r8.py | 57 +++++++++++++++++++++++++++++++++++++++-----
 3 files changed, 76 insertions(+), 15 deletions(-)

> git diff a617432 -- tests/test_harvester.py r1 r2 r3 r4 r5 r7 r9 qa_qc/probe_findings.py requirements.txt
(empty)
```

- **Harvester**: one hunk. Only the allowlist comment (rewritten to cite the owner ruling / NC-ND exclusion / strictness for unlisted versions) and four tuple entries replaced by eight. No function, no machinery line touched (`_license_allowed`, `_normalize_license_value`, `_license_allowlist_from_config`, the gate, validator, manifest are all byte-identical).
- **YAML**: only the `license_allowlist` block and its comment; comment now states NC/ND blocked by default and share-alike accepted.
- **r8 tests**: five hunks, all inside the two sanctioned adaptations (`test_license_matching_wildcards_and_case`, `test_default_allowlist_composition`) plus the new `test_default_config_blocks_nc_licensed_dataset_pre_llm`. No other assertion touched.
- **r9**: byte-identical, so its synthetic `"cc-by*"` validator input (line 140) is untouched as required.

## 2. Composition and parity (`qa_qc/reports/MICRO-1_verify.py`, 13/13 PASS)

```
DEFAULT_LICENSE_ALLOWLIST = ['mit','apache-2.0','bsd-*','cc-by','cc-by-3.0','cc-by-4.0',
                             'cc-by-sa','cc-by-sa-*','cc0-*','public-domain','unlicense','other']
categories.yaml license_allowlist  == constant, order-exact          (PASS)
```

28-case matching matrix against the **default** list (all as mandated):

- blocked: `cc-by-nc-4.0`, `CC-BY-NC-4.0`, `cc-by-nc-sa-4.0`, `cc-by-nd-4.0`, `cc-by-nc`, `cc-by-2.0`, `cc-by-1.0`, `gpl-3.0`, `agpl-3.0`, `cc-by-4.0 | cc-by-nc-4.0`, `cc-by-sa-4.0 | cc-by-nc-sa-4.0`
- allowed: `cc-by`, `cc-by-3.0`, `cc-by-4.0`, `CC-BY-4.0`, `cc-by-sa`, `cc-by-sa-4.0`, `cc-by-sa-3.0`, `cc-by-4.0 | mit`
- unchanged rows: `mit`/`MIT`, `apache-2.0`, `bsd-2-clause`, `bsd-3-clause`, `cc0-1.0`, `public-domain`, `unlicense`, `other`

`cc-by-sa-*` admits no NC combination (`cc-by-nc-sa-4.0`, `cc-by-nc-sa-3.0`, `cc-by-nc-sa`, `cc-by-nc-nd-4.0` all blocked) while still admitting `cc-by-sa-4.0` / `cc-by-sa-3.0`; the unversioned `cc-by-sa` is covered by its literal pattern.

## 3. Default-config end-to-end

With a config carrying **no** license keys (module defaults), through the real `harvest_category`:

```
cc-by-nc-4.0  -> LICENSE_BLOCKED, license recorded, llm=0, loader=0, counters.license_blocked=1
cc-by-sa-4.0  -> HARVESTED,        license recorded, llm=1, loader=1, counters.datasets_harvested=1
cc-by-4.0     -> HARVESTED
```

Machinery semantics unchanged on explicit lists: fnmatch wildcards, case-insensitivity, multi-license all-parts, and `_license_allowlist_from_config(None)` now returning the narrowed default.

## 4. Adaptation ratification

- `test_default_allowlist_composition`: 17 → **23** cases (`cc-by-nc-4.0` flipped True→False as the mandate requires; adds cc-by / cc-by-3.0 / cc-by-sa / cc-by-sa-4.0 / cc-by-nd-4.0 / cc-by-nc-sa-4.0 / cc-by-2.0). The old pin directly encoded the now-forbidden breadth (E-1/E-2 precedent applies); the new pin is an exact-set/mandated-direction pin and is **stronger**, not weaker.
- `test_license_matching_wildcards_and_case`: 10 → **17** cases; the hand-rolled allowlist's `cc-by*` is replaced by the five explicit CC patterns — necessary, because the spec'd BLOCKED rows (NC/ND/2.0) cannot hold against the blanket wildcard. All other rows preserved.
- New `test_default_config_blocks_nc_licensed_dataset_pre_llm` pins the owner's headline guarantee end-to-end on a config with no license keys.
- No assertion outside these was added, removed or adjusted.

## 5. Battery

```
> python -m pytest tests -q            246 passed in 7.51s   (232 + 14 new params)
> python -m pyflakes … tests qa_qc    0
> python qa_qc/probe_findings.py      2/13 (P2a/P2b only), no flips
> r9 shipped-yaml validator canary    PASS (test_validate_config_canary_on_shipped_categories_yaml)
```

## 6. Flags (non-blocking)

1. **Stale comment in an otherwise untouched test:** `tests/test_remediation_r8.py:403` still reads `# cc-by* passes the default list` next to the `cc-by-4.0` harvest. The assertion remains correct (it passes via the explicit `cc-by-4.0` pattern), but the comment now names a removed pattern. A one-word fix would keep the file truthful; it is a comment only, not an assertion or logic change.
2. Historical mentions elsewhere are out of scope and correct as history: `tests/test_remediation_r9.py:140` (`cc-by*` validator **input**, must stay) and `REMEDIATION_PLAN.md:72` (R-8 brief example). The cycle_log records the owner decision and the narrowing.
3. Policy note (already owned by the auditor): the retained generic `other` tag can still admit a dataset whose card says "other" regardless of its actual terms — inherent to the Hub's generic tag and explicitly part of the mandated composition.

## QA artifacts

- `qa_qc/reports/MICRO-1_verify.py` — 13 checks, all PASS (exit 0)

VERDICT: PASS