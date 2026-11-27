# QA/QC Report — R-8, iteration 1

- Task: `R-8 | P1 | License capture (expand=["license"] / card_data) + license_allowlist in config; record license per dataset in state DB and manifest | H-4`
- Acceptance criteria (verbatim): "Datasets with disallowed licenses skipped pre-LLM with `LICENSE_BLOCKED` status; manifest lists license per harvested dataset"
- Binding brief: REMEDIATION_PLAN.md §3 R-8 (read in full; sanctions `expand=["cardData","gated","lastModified","sha"]` because hub 1.33 rejects `expand=["license"]`, and states: "Manifest per-dataset license (manifest enrichment proper is R-9; store the data now)").
- Repo: HEAD `5908aac`, tree DIRTY: `gemma_dataset_harvester.py` (+299/−26), `categories.yaml` (+18), `tests/test_remediation_r5.py` (1 line), `tests/test_remediation_r8.py` (new, 64 tests). Verifier: DeepSeek V4.1 Flash 1017 (no source/test edits).

## Verdict summary

| # | Gate | Result |
|---|------|--------|
| 1 | `pytest tests -v` | **PASS** — 210 passed (146 + 64) |
| 2 | byte-identity (r1–r4, r7, `test_harvester.py`, probes, `requirements.txt`) | **PASS** — all empty diffs; r5 diff is exactly the one line |
| 3 | `pyflakes gemma_dataset_harvester.py tests qa_qc` | **PASS** — 0 |
| 4 | Probes | **PASS** — 2/13, only P2a/P2b confirmed, no flips |
| 5 | Scope | **PASS** — exactly the 4 expected files |
| 6 | Gate is pre-LLM/pre-stream (own spies) | **PASS** — 0 LLM, 0 loader calls on block |
| 7 | Matching matrix / multi-license all-parts | **PASS** — 18-case matrix, 7 recorded families carry license |
| 8 | Missing-license policies, migrations, bounds, never-purge | **PASS** — 24/24 checks |
| 9 | Live hub expand behaviour | **PASS** — `cardData` expand works on 3 real datasets; plain call returns `card_data=None` |
| 10 | r5 one-line adaptation | **RATIFIED** |
| 11 | Manifest criterion | **PASS as scoped by the binding brief; literal clause not met — see flag 1** |

**Overall: PASS**, with flag 1 (manifest clause) requiring an explicit auditor record — the acceptance line as written says the manifest lists license per harvested dataset, while the binding brief assigns "manifest enrichment proper" to R-9 and asks R-8 to "store the data now" (done). QA cannot silently waive a verbatim criterion, so it is surfaced here rather than assumed.

---

## 1. Battery

```
> python -m pytest tests -q
210 passed in 8.48s            (harvester 3, r1 17, r2 22, r3 13, r4 18, r5 33, r7 40, r8 64)

> git diff 5908aac -- tests/test_harvester.py tests/test_remediation_r1.py tests/test_remediation_r2.py \
      tests/test_remediation_r3.py tests/test_remediation_r4.py tests/test_remediation_r7.py \
      qa_qc/probe_findings.py requirements.txt
(empty)

> git diff 5908aac -- tests/test_remediation_r5.py
-    assert gh.SCHEMA_VERSION == 3
+    assert gh.SCHEMA_VERSION >= 3  # R-8 raised the floor to 4; this test pins the v2 -> v3 step

> python -m pyflakes gemma_dataset_harvester.py tests qa_qc     -> 0

> python qa_qc/probe_findings.py
[BUG-CONFIRMED] P2a, P2b
PROBES COMPLETE: 2/13 suspected defects confirmed.      (exit 1, expected; P1a/b/c, P4, P5x3, P6, P7, P8 all INFO)
```

Scope: `categories.yaml`, `gemma_dataset_harvester.py`, `tests/test_remediation_r5.py`, `tests/test_remediation_r8.py` — exactly the expected four.

**Deviation ratified.** The r5 line is a one-line time-capsule pin (`SCHEMA_VERSION == 3`) that contradicts R-8's mandated 3→4 bump; `>= 3` preserves its intent (a real v2 DB gains `next_eligible_at` and is bumped to the current schema), and nothing else in the file changed.

## 2. Acceptance criteria

| Criterion | Verdict | Evidence |
|---|---|---|
| "Datasets with disallowed licenses skipped pre-LLM with `LICENSE_BLOCKED` status" | **PASS** | Own spies (`R-8_iter1_verify.py` (a)): `cc-by-nc-4.0` against a narrowed allowlist → `LICENSE_BLOCKED`, `llm=0`, `loader=0`, license column populated, no staging/corpus/content claims. Missing-license + `block` → same, license NULL. Status is 30 chars (≤64) and is in `TERMINAL_STATUSES` so it is version-stable with no timer/attempts consumption. |
| "manifest lists license per harvested dataset" | **PASS as amended by the binding brief; literal clause NOT met** | The license is recorded per dataset in `harvested_datasets.license` and exposed via `dataset_row(...)["license"]` (verified end to end for 7 status families). `harvest_manifest.json` however is still `{generated_at, categories:[summary…]}` (`main()` :2123-2137) and contains **no** license entries. The binding brief explicitly assigns "manifest enrichment proper" to R-9 and asks R-8 to "store the data now"; the coder's r8 docstring says the same ("dataset_row exposes it for R-9's manifest work"). — **flag 1** asks the auditor to record that amendment (or order the ~10-line manifest addition). |

## 3. Firsthand verification — `qa_qc/reports/R-8_iter1_verify.py` (24/24 PASS)

```
[PASS] (a) disallowed license blocked with 0 LLM calls and 0 loader calls; row ('LICENSE_BLOCKED','cc-by-nc-4.0',0,None)
[PASS] (a) blocked row pre-row-loop: no staging, no corpus, no content claims
[PASS] (a) discovery requested expand ['cardData','gated','lastModified','sha']
[PASS] (b) allowed 'MIT ' -> HARVESTED, license column 'MIT', dataset_row exposes it
[PASS] (c) 18-case matrix: 'MIT '/'Mit'/'  apache-2.0  '/bsd-2/3/cc-by-4/cc-by-nc/cc0-1/public-domain/unlicense/other,
           unknown/gpl blocked, ['mit','gpl-3.0'] blocked (all-parts), ['mit','apache-2.0'] allowed
[PASS] (c) multi-license card list -> 'mit | apache-2.0' (None entries skipped)
[PASS] (d) missing license + allow: proceeds, license NULL, license_warning in schema_json
[PASS] (d) missing license + block: LICENSE_BLOCKED pre-stream (0/0), descriptive reason
[PASS] (e) binding-level TypeError falls back to the plain call; expand composition exactly the 4 properties
[PASS] (e) gated datasets still filtered when expand is supported (contract property alive)
[PASS] (f) LICENSE_BLOCKED version-stable; sha change re-enables
[PASS] (g) 5x LICENSE_BLOCKED -> attempts 0 / next_eligible_at NULL; resets a live error streak (2 -> 0 -> next error 1)
[PASS] (h) real v3 DB -> v4 (license column added, seeded row intact), second open no-op; pre-R-3 DB chains to v4
[PASS] (i) license-blocked re-harvest purges neither the last good version's staging nor another dataset's staging
[PASS] (j) allowlist coercion: None/[]/""/blank-list/int -> default; "mit" -> one pattern; whitespace trimmed
[PASS] (k) 600-char license -> status 'LICENSE_BLOCKED', license capped 500, reason 500
[PASS] (l) license threaded to 7 recording families (HARVESTED, LOAD_ERROR, GEMMA_ERROR, SCHEMA_INVALID,
           HARVESTED_EMPTY, REJECTED_BY_GEMMA, EMPTY_DATASET) all ('<status>','mit')
[PASS] (m) dataset_row exposes license per dataset (the data R-9's manifest needs)
FAILURES: 0
```

## 4. Live hub spot (network available)

```
rajpurkar/squad                  card_data=DatasetCardData  license=cc-by-sa-4.0   gated=False sha=7b6d24c4 last_modified=2024-03-04
rajpurkar/squad_v2               card_data=DatasetCardData  license=['cc-by-sa-4.0'] gated=False sha=3ffb306f last_modified=2024-03-04
SQuADDS/SQuADDS_PlanarCapacitance card_data=DatasetCardData license=cc-by-4.0      gated=False sha=36a844ee last_modified=2026-11-18
plain list_datasets (no expand): card_data = [None, None]
```

Confirms the brief's sanctioned deviation: `expand=["cardData","gated","lastModified","sha"]` works, licenses arrive via `card_data` (str and list forms), and `gated`/`sha`/`last_modified` survive the expand; the unenriched call yields no license, so the enrichment is load-bearing.

## 5. Config / doc accuracy

- `categories.yaml` defines `license_allowlist` and `license_missing_policy` under `harvester:` with exactly the spellings the code reads; the comments state fnmatch/case-insensitivity, the all-parts rule, the `cc-by*` NC breadth disclosure, and the allow|block default. ✔
- Taxonomy doc-block gained `LICENSE_BLOCKED` in the terminal list, the non-failure/streak-reset list, and the pre-row-loop retention list; all three match observed behaviour ((f), (g), (i)). ✔
- Module docstring R-8 note matches behaviour; `requirements.txt` untouched (fenced, flag 7). ✔

## 6. Flags (non-blocking, for the auditor)

1. **Manifest clause (needs an explicit ruling).** Verbatim criterion: "manifest lists license per harvested dataset" — `harvest_manifest.json` has no license entries. The binding brief explicitly defers manifest enrichment to R-9 ("store the data now"), and the data is stored + exposed. Ask the auditor to either record the amendment on the audit row, or order the minimal addition (e.g. per-category `datasets: [{dataset_id, status, license}]` fed from `dataset_row`), which would not conflict with R-9's incremental-manifest work.
2. **Default allowlist NC breadth (policy, mandated composition).** Shipped `cc-by*` matches `cc-by-nc-4.0` and `cc-by-nc-sa-*` — verified `_license_allowed('cc-by-nc-4.0', DEFAULT) is True`. Blocking NC today requires narrowing `categories.yaml`; the yaml comment discloses this. Auditor/policy call (the plan told the coder to ship this list).
3. **`LICENSE_BLOCKED` resets the shared failure streak** (verified 2 → 0). Defensible (policy outcome, not a failure) and documented, but it means a dataset alternating real errors with license blocks restarts its backoff. One-line change if the auditor prefers preserve.
4. **Fail-open allowlist coercion.** `license_allowlist: []` / `""` / non-list all fall back to the permissive default (verified). Acceptable for now; R-9's config validator should reject an explicitly empty allowlist rather than silently widening it.
5. **Non-TypeError expand failure is not retried.** The fallback only catches `TypeError`; a hypothetical hub that accepts the kwarg but rejects it server-side (HTTP 400) would make `fetch_top_datasets` swallow the error per rank source and could leave a category with zero candidates (verified with an HTTP-400 stub). The installed hub 1.33 works, and pre-expand versions raise TypeError, so this is latent; R-16's requirements work should pin the hub floor and/or the fallback should broaden to `Exception` with a plain retry.
6. **Per-record license stamping into staging rows** is not done (license lives on the state row only) — explicitly deferred to R-9 by the coder and listed in this task's triage; note that a corpus row's license provenance is therefore only joinable via `source_dataset` + state DB.
7. **`requirements.txt` floor vs the `expand` kwarg** — untouched as fenced; R-16 owns pinning (the current floor 0.23.0 predates the kwarg, hence the TypeError fallback).
8. **Migration consequence:** pre-R-8 rows keep `license = NULL` until their next recording, and `needs_harvest` skips an unchanged HARVESTED row — so existing corpus licenses populate only on a version change or operator row-delete. Worth an R-9/R-16 backfill note (e.g. a one-off "refresh licenses" pass).
9. **Version-stable blocking means a license-only upstream change is not detected** (LICENSE_BLOCKED persists until sha/last_modified changes, or an operator deletes the row). Consistent with the R-5 taxonomy; document it with the operator-recovery note.

## 7. Doc/behaviour spot-check of the coder's claims

All verified: expand 4-list (+TypeError fallback), direct-attr-then-card_data extraction (object and mapping), multi-license join with all-parts, case-insensitive fnmatch, defaults permissive when keys are absent, gate after `needs_harvest` and before stream-open/LLM, `LICENSE_BLOCKED` in `TERMINAL_STATUSES`/`_KNOWN_STATUS_CODES`, license at every `record_result` site, schema 3→4 with an idempotent column migration, bounded reason/license, and no purge on block.

## QA artifacts

- `qa_qc/reports/R-8_iter1_verify.py` — 24 checks, all PASS (exit 0)

VERDICT: PASS