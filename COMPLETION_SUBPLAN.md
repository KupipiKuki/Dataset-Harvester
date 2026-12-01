# Completion & decision sub-plan (2026-11-30)

Purpose: close out the project at its current state. The audit mandate, the first
live defect, and the remote/CI activation are **done**; what remains is a small set
of **owner decisions** plus a short task list that depends on them. This document
is the reviewed evidence, the decision register, and the ordered sub-plan. It is
read alongside `PROJECT_STATE_HANDOFF.md` (state), `AUDIT_REPORT.md` §8 (closure),
`MODULE_SPLIT_PLAN.md` (split design) and `live/LIVE_RUN_NOTES.md` (live evidence).

Status of this document: **proposed**. It becomes binding when the owner resolves
§3 and the tasks in §4 are scheduled or explicitly dropped.

---

## 0. Verified baseline (measured 2026-11-30, HEAD `7bf7a4a`)

Everything below was **re-run by the orchestrator**, not copied from a report.

| Check | Command | Result |
|---|---|---|
| Suite | `python -m pytest tests -q` | **619 passed, 1 skipped** (skip = `dataset_freshness_auditor` canary, expected) |
| Coverage | `coverage run --source=gemma_dataset_harvester -m pytest tests -q` | **99% — 1678 stmts, 22 missed** |
| Lint | `python -m pyflakes gemma_dataset_harvester.py tests qa_qc/probe_findings.py` | exit 0 |
| Probes | `python qa_qc/probe_findings.py --expect-fixed` | **0/13**, sentinel exit 0 |
| Speed leg | `pytest -m parallel_speed -s` ×3 | **3.28x / 3.19x / 3.23x**, 0/3 fail |
| CI | GitHub Actions, `main` | **green ×2** — `46328096542` (first push) and `46328352807`; lint + test 3.11/3.13/3.14 + speed |
| Repo | `git status`, `git ls-remote` | clean; local `main` == `origin/main`; 44 commits; 406 tracked files |
| Live (LIVE-1 re-run) | `--config live/smoke_categories.yaml --timeout 900` | exit 0; quarantine **130 → 41**; corpus **196 → 247**; `flytech` `HARVESTED` |

Review method: full battery re-run; diff and registry reads for the verification
paths; greps for `TODO/FIXME/deferred` across code and docs; cross-check of every
doc claim that names a number, a branch, or a status.

Coverage residue (all defensive/entry-point, no untested business logic):
`:211-222`, `:233-240` import guards; `:2776`, `:2814` codemod `continue`;
`:5342-5343` `_read_json` oserror; `:5357-5358`, `:5369-5370`, `:5401-5402`
lockfile/recovery `OSError`; `:5895`, `:5899` CLI entry.

---

## 1. Completion ledger — what is done

| Workstream | State | Evidence |
|---|---|---|
| Audit findings C-1…L-8 (24) | **complete** | probes 13/13 → **0/13**; `AUDIT_REPORT.md` §6 all `✅ DONE` |
| Bands P0 / P1 / P2 / P3 / A-1 | **closed** | `AUDIT_REPORT.md` §8.1, §8.7 |
| LIVE-1 fence stripping | **complete** | commit `18b301d`; QAQC PASS, auditor APPROVE; live re-run `1d26399` |
| Remote + CI | **complete** | `origin/main`, Apache-2.0 `LICENSE` preserved by `7793cfa`; first push green (R-16 C1 executed) |
| Owner decisions 1-7 (`AUDIT_REPORT.md` §8.6) | **resolved** | record budget, module split deferred, live-first path, external auditor stub, near-dup deferred, license posture, CI/remote (now activated) |
| SPLIT plan on file | **decided (deferred)** | `MODULE_SPLIT_PLAN.md` |
| External auditor | **decided (stub kept)** | `docs/FRESHNESS_AUDITOR_CONTRACT.md` |

No functional defect was found in this review pass. The findings below are
metadata, documentation, or decision gaps — not regressions.

---

## 2. Review findings (new in this pass)

**F-1 [material · packaging] License metadata contradicts the repository.**
`pyproject.toml` declares `license = { text = "MIT" }`, but the repository
`LICENSE` is **Apache-2.0** (from the host's initial commit, preserved in
`7793cfa`). For a public package this is a legal-metadata defect. Fix in `META-1`
after `D-1`.

**F-2 [material · documentation] The state handoff is materially stale.**
- `PROJECT_STATE_HANDOFF.md` §5.4 still lists seven items as open; all seven were
  ruled on at the R-16 gate (cycle log: F1-F8 closed; durable rulings D1-D7).
- §7 rows 8 ("no split plan") and 10 ("CI has never executed") are false.
- §2's speed caveat ("3/8 samples fail"), §9 file map ("5,810 lines") and
  Appendix C ("No git remote") are superseded.
- `live/README.md` §5 still says "no remote is configured".
- `MODULE_SPLIT_PLAN.md` and `README.md` quote 5,810 lines / 609 tests.
- `AUDIT_REPORT.md` §8.5 rows 6/8 and §8.6 item 7 are historical; do **not**
  rewrite a dated addendum — append a one-paragraph post-closure note instead.
Fix in `DOC-1`.

**F-3 [material · correctness gap] Java has no freshness check on the live path.**
`configs/production_categories.yaml` includes `java` with `verifier: java_static`.
That maps to `java_external`, which returns `(True, [])` when
`dataset_freshness_auditor` is absent (`gemma_dataset_harvester.py:1912-1922`).
The package is not installed, so **every Java record passes unverified**. This is
documented (A-1 #2) but it becomes live-relevant the moment java is harvested.
Decision `D-2`.

**F-4 [observation · perf] R-14 speed residual no longer reproduces.**
3/3 local samples at 3.19-3.28x plus CI's best-of-3 green; the R-16 slow mode
(2.28-2.37x) has not appeared in any run since. Recommendation: close with a
monitoring note, keep the test, the 3.0 threshold and `_SIM_LLM_MS` untouched.
Decision `D-7`.

**F-5 [observation · quality] Coverage residue is defensive only.**
22 lines (listed in §0), concentrated in import guards, codemod `continue`,
lockfile/recovery `OSError` branches, and `if __name__` entry. Accepting 99% is
defensible; pinning them is cheap but low value. Decision `D-8`.

**F-6 [observation · ops] `datasets` compatibility evidence is stronger than
recorded.** The CI test job installs `-e ".[dev]"`, and `datasets>=2.19.0` is a
runtime dependency — so the green 3.11/3.13/3.14 runs already prove the package
**installs** on all three. They do not prove `import datasets`. Add one line to
CI (`CI-1`) to close A-1 residual 11 with an import and version print.

**F-7 [observation · docs] Quickstart drift.** `README.md` shows
`ollama pull gemma3:12b`, while the shipped `categories.yaml` points at the
llama.cpp router with `gemma-4-31B`. Keep the Ollama example only if labelled as
"example config", or update it to the shipped endpoint. Covered by `DOC-1`.

**F-8 [observation · repo hygiene] Seven tracked files carry CRLF in the working
tree while their blobs are LF** (recorded as INFO by `qa_qc/tree_audit.py`;
`core.autocrlf=false` locally). Optional single `--renormalize` commit.
Decision `D-9`.

**F-9 [observation · surface] The public repo contains `.opencode/` (the restored
in-harness rig) and `archive/` (the previous rig).** No secrets; model IDs only.
Keep or prune is an owner call. Decision `D-11`.

**F-10 [observation · versioning] `pyproject.toml` version is `0.9.0` while
`HARVESTER_VERSION` is `0.9.0-live1`.** Deliberate and documented (package version
vs corpus-state marker). No action unless the owner wants them linked.
Decision `D-12`.

---

## 3. Decision register (owner)

Each row states the options, the recommendation, and what is blocked until it is
decided. "Recommended" is the default if the owner delegates.

| ID | Decision | Options | Recommendation | Blocks |
|---|---|---|---|---|
| **D-1** | Repository license | (a) Apache-2.0 (match `LICENSE`) · (b) MIT (match pyproject, replace LICENSE) | **(a)** — the host chose Apache-2.0; change pyproject to `license = "Apache-2.0"` | `META-1` |
| **D-2** | Java freshness | (a) accept documented passthrough · (b) implement a built-in Java check · (c) drop java from the first production run | **(b) if java is in the first run, else (c)** — shipping unverified Java records defeats the freshness guarantee | `JAVA-1`, `LIVE-2` scope |
| **D-3** | Production harvest scope | (a) python only · (b) python + power_systems (both python-AST verified) · (c) all seven (java, QA passthrough) | **(b)** first, then (c) after `JAVA-1` and a QA-passthrough note | `LIVE-2` |
| **D-4** | Near-duplicate (MinHash) | (a) keep deferred until a corpus exists · (b) implement now · (c) measure first, then decide | **(c)** — run `NEAR-1` on the production corpus; only implement if the measured near-dup rate is material | `NEAR-1` |
| **D-5** | Module split | (a) defer until after `LIVE-2` · (b) start now · (c) accept monolith permanently | **(a)** — `MODULE_SPLIT_PLAN.md` design B (facade, zero test churn) after the first production corpus | `SPLIT-1` |
| **D-6** | External auditor package | (a) keep stub · (b) build to the documented contract | **(a)** — built-in Python AST covers the live path; revisit only if real-package audit fidelity is needed | `AUD-1` |
| **D-7** | R-14 speed residual | (a) close as not reproduced, monitor · (b) keep investigating | **(a)** — 3/3 local + CI best-of-3 green since R-16 | — |
| **D-8** | Coverage residue (22 lines) | (a) accept 99% · (b) pin the defensive branches | **(a)** — no business logic uncovered; the CI gate is 85% | `COV-1` |
| **D-9** | CRLF renormalization | (a) one `--renormalize` hygiene commit · (b) leave | **(a)** — cheap now that CI is public; verify CR=0 after | `HYG-1` |
| **D-10** | Probe sentinel unit pin | (a) add a subprocess test for the inverted exit semantics · (b) leave to CI | **(a)** — small, closes R-16 durable ruling D4's optional gap | `TEST-1` |
| **D-11** | `.opencode/` + `archive/` in public repo | (a) keep · (b) remove/ignore | **(a)** — they document how the work was produced; no secrets | — |
| **D-12** | Package version vs state marker | (a) keep separate · (b) single-source them | **(a)** — the separation is deliberate and documented | — |

### 3.1 Owner resolutions — adopted 2026-11-30

All twelve rows resolved as recommended. Binding consequences:

| ID | Resolution | Consequence |
|---|---|---|
| D-1 | **Apache-2.0** | `META-1` aligns `pyproject.toml` to the repository `LICENSE` |
| D-2 | **Java excluded from LIVE-2**; a built-in Java check (`JAVA-1`) is required **before java is added to any run**. The shipped templates keep `java`, so `DOC-1` must warn that all-seven runs harvest java unverified without the external package | `JAVA-1` becomes a gate, not a Wave-2 task |
| D-3 | **python + power_systems** first (both verified by the built-in python AST check) | `LIVE-2` runs `--category python` then `--category power_systems` |
| D-4 | **Measure first** | `NEAR-1` after `LIVE-2`; MinHash only if the rate is material |
| D-5 | **Split after LIVE-2** | `SPLIT-1` in Wave 3, design B |
| D-6 | **Keep the auditor stub** | no `AUD-1` unless the owner reopens |
| D-7 | **Close the speed residual** as not reproduced (3/3 local + CI best-of-3) | keep test/threshold/`_SIM_LLM_MS` untouched; monitor |
| D-8 | **Accept 99% coverage** | no `COV-1` |
| D-9 | **Renormalize CRLF** in one hygiene commit | `HYG-1` in Wave 4 |
| D-10 | **Add the probe-sentinel unit pin** | `TEST-1` in Wave 4 |
| D-11 | **Keep `.opencode/` and `archive/`** | no action |
| D-12 | **Keep package version and state marker separate** | no action |

LIVE-2 therefore proceeds without java: the Java defect (`F-3`) cannot reach a
corpus, and `JAVA-1` is the entry condition for adding the java category later.

---

## 4. Task backlog (sub-plan)

Effort is indicative (0.5 = a short task, 2 = a focused day). Every code task runs
the standard cycle: coder → QAQC → auditor, orchestrator commits only on APPROVE.
Doc-only tasks may be orchestrator-owned but still get an independent read.

### Wave 0 — no decisions needed (can start immediately)

**DOC-1 — Documentation truthfulness sweep.**
Acceptance: every number/status claim in `PROJECT_STATE_HANDOFF.md` (HEAD, line
count 5,899, 619 tests, §2 speed caveat, §5.4 all-resolved, §7 rows 8/10/13,
§9/Appendix C), `live/README.md` §5, `README.md` quickstart, `MODULE_SPLIT_PLAN.md`
counts, and `CI_ACTIVATION.md` reflects HEAD; `AUDIT_REPORT.md` §8 gets a dated
post-closure note (no rewrite of the addendum). Grep gate: no "5,810", "609
passed", "no remote", or "CI has never executed" outside dated historical
sections. Effort 0.5.

**CI-1 — Dependency import evidence.**
Acceptance: the `test` job adds `python -c "import datasets, huggingface_hub, yaml; print(versions)"`.
A green run on 3.11/3.13/3.14 becomes the evidence for A-1 residual 11; record
the run URL in the cycle log. Effort 0.25.

### Wave 1 — metadata (depends D-1)

**META-1 — License metadata alignment.**
Acceptance: `pyproject.toml` license matches `LICENSE`; `README.md` states the
license; `python -m build`/`pip install -e ".[dev]"` still works; CI green.
Effort 0.25.

### Wave 2 — first production harvest (depends D-2, D-3)

**LIVE-2 — Promoted production harvest.**
Acceptance: preflight PASS on `configs/production_categories.yaml`; scoped run per
D-3 (`--category` one at a time); no `GEMMA_ERROR` storm; manifest covers every
attempted category; per-category quarantine/records recorded in
`live/LIVE_RUN_NOTES.md`; state DB rows inspected; exit code 0 or a documented
category failure. If java is included, `JAVA-1` precedes it.
Effort 0.5-1 (runtime dominated by the 31B endpoint).

**JAVA-1 — Java freshness fallback (only if D-2 = b).**
Acceptance: a built-in Java check (deterministic parse/structural check, no new
heavy dependency) is used when the external package is absent; fenced/valid Java
passes, structurally broken Java quarantines; the manifest's `freshness_strategy`
distinguishes `java_external` (package present) from the fallback; tests pin both
paths and the both-world battery stays green. Scope fence: no change to the Python
path or the record schema. Effort 1.

### Wave 3 — corpus quality (depends LIVE-2)

**NEAR-1 — Near-duplicate measurement.**
Acceptance: a read-only one-off script reports, for the production corpus, the
share of near-duplicate pairs under a stated MinHash/LSH configuration, and the
decorated-variant split-flip count; results go in `live/LIVE_RUN_NOTES.md` and feed
D-4. No pipeline change in this task. Effort 0.5.

**SPLIT-1 — Module split execution (only if D-5 = a, after LIVE-2).**
Acceptance: execute `MODULE_SPLIT_PLAN.md` design B one stage at a time; after
every stage: 619+ tests green, pyflakes 0, probes 0/13, tree audit PASS, CI green;
no test weakening, no probe edits, no behavior change outside import seams; the
plan's own acceptance tests (patch-target compatibility) pass. Effort 2-3.

### Wave 4 — optional hygiene (per D-8…D-10)

**TEST-1** — subprocess test pinning `--expect-fixed` exit 0 vs default exit 1. 0.25.
**COV-1** — pin the six defensive branches (only if D-8 = b). 0.5.
**HYG-1** — `git add --renormalize .`; verify CR=0 and no content diff. 0.25.
**AUD-1** — external auditor package (only if D-6 = b). 2+.

---

## 5. Order and gates

```
Wave 0   DOC-1, CI-1                      (independent)
Wave 1   META-1                           (after D-1)
Wave 2   JAVA-1? -> LIVE-2                (after D-2, D-3)
Wave 3   NEAR-1 -> D-4 revisit; SPLIT-1   (after LIVE-2, D-5)
Wave 4   TEST-1 / COV-1 / HYG-1 / AUD-1   (per decisions)
```

Per-task gate (unchanged): full suite, pyflakes, probes 0/13 (sentinel exit 0),
tree audit, CI green on push. Never weaken a test or edit the 13 probe assertions.
Never commit `live_smoke/` or `harvester_state.db`.

---

## 6. Definition of done for "complete and decided"

The project is closed when **all** of these are true:

1. Every row in §3 has a recorded resolution (no blank options).
2. Every §4 task is either **done** (merged, audited, CI green) or **explicitly
   dropped** with a one-line rationale in this file.
3. `DOC-1` has run: no stale claim in the operational docs (§4 grep gate).
4. `META-1` has run: repository metadata (license, version, README) is truthful.
5. `LIVE-2` has produced the first promoted corpus, or the owner has explicitly
   deferred the production run (recorded here with the reason).
6. The standing gate is green at HEAD: 619+ passed, pyflakes 0, probes 0/13,
   CI green, local == remote.

---

## 7. Risks to this plan

| Risk | Impact | Mitigation |
|---|---|---|
| Java shipped without a freshness check (`F-3`) | stale/incompatible Java records enter the corpus silently | `D-2` must resolve before java is ever included in a production run |
| License mismatch (`F-1`) | legal-metadata ambiguity for a public package | `META-1` in Wave 1 |
| Production run surfaces new corpus-shape defects (the LIVE-1 pattern) | new live tasks, schedule slip | expect a `LIVE-3`; the LIVE-1 cycle is the template (0.5-1 dd per finding) |
| Split churn (`SPLIT-1`) destabilizes 619 tests / 13 probes | regression risk for no functional gain | design B (facade, zero test churn), one stage per commit, full gate each stage |
| Near-dup policy deferred too long | corpus quality debt compounds | `NEAR-1` measures early in Wave 3; decision follows data, not intuition |
| Docs drift recurs | the next session acts on false state (this pass found 6 instances) | `DOC-1` grep gate + "update the handoff in the same commit" rule |

---

## 8. Immediate next action

- If the owner delegates: adopt every "Recommended" in §3 and start Wave 0
  (`DOC-1`, `CI-1`) plus `META-1`.
- If the owner wants to decide: answer §3 (12 rows), then Waves 0-4 run in order.

---

## 9. Progress log

### 2026-11-30 — decisions adopted; Wave 0 + META-1 complete

- §3 resolved: all 12 decisions adopted as recommended (§3.1). Java excluded from
  `LIVE-2`; `JAVA-1` gates any future java run.
- **DOC-1 complete**: handoff §2/§5.4/§7/§9/Appendix C refreshed; `live/README.md`
  §5 updated and a java warning added; `README.md` quickstart updated + License
  section; `MODULE_SPLIT_PLAN.md` counts refreshed; `AUDIT_REPORT.md` §8.8 dated
  post-closure note appended (addendum not rewritten).
- **CI-1 complete**: the test job now asserts `datasets` / `huggingface_hub` /
  `pyyaml` import and prints versions. Green on `e54df93` — run
  `46331090315` (lint, test 3.11/3.13/3.14, speed all success), which closes
  A-1 residual 11 empirically.
- **META-1 complete**: `pyproject.toml` license aligned to Apache-2.0 (matches
  `LICENSE`).
- Gate at this commit: 619 passed / 1 skipped; pyflakes 0; probes 0/13 (sentinel
  exit 0); YAML and TOML parse checked locally.
- Next: **`LIVE-2`** — preflight then `--category python`, then
  `--category power_systems`, on `configs/production_categories.yaml`.

### 2026-11-30 — LIVE-2 complete; new findings

`LIVE-2` ran on the production profile (details in `live/LIVE_RUN_NOTES.md`):

- **python**: two passes (the endpoint dropped mid-run; 14 `GEMMA_ERROR` rows
  were deleted and recovered). Final: 33 `HARVESTED`, corpus **13,009 records**
  (11,727 train / 1,282 eval), quarantine queue **4,745**, zero `GEMMA_ERROR`.
- **power_systems**: the shipped query `"power systems grid"` returns **0** Hub
  results. Fixed to `"power system"` (and `electrical` from `"electrical
  engineering circuits"` to `"electrical engineering"`); the corrected query
  still yields only numeric/grid metadata, rejected by the schema gate. **0
  records** — a roster mismatch, not a pipeline defect.

New findings and the decisions they need:

| ID | Item | Evidence | Recommendation |
|---|---|---|---|
| **D-13** | `power_systems` roster | 4 candidates, 3 rejected as numeric/metadata, 1 PDF `LOAD_ERROR`; 0 records. Hub search does not surface power-systems code corpora | **Drop `power_systems` from the production profile** (keep it in the template as a documented empty-yield category), or replace it with a hand-built source list |
| **LIVE-3** | Prose-prefixed code | 499 of 2,712 python quarantine events contain a fenced block preceded by prose; extracting the first fenced block would recover them | **Implement**: extract the first fenced block when a fence exists anywhere; leave fence-free text byte-identical; no change for the pure-wrapping case |
| **LIVE-4** | Silent zero discovery | `datasets_checked: 0` + `discovery_errors: []` + exit 0 hid the power-systems query bug | **Optional**: one WARNING line when every rank source returns zero candidates (no status change) |
| **DOC-2** | `quarantined` counter ≠ queue depth | 6,680 events across passes → 4,745 unique materialized records (compaction dedups by content) | **Document**: add a `quarantine_semantics` manifest note, mirroring `records_saved_semantics` |

LIVE-3 is the only new code task. It follows the LIVE-1 pattern (choke point,
pure helper, 10-ish tests, falsification at `18b301d`), and its own live re-run
would measure the 499-record recovery. LIVE-4 is a one-line observability
change. DOC-2 is documentation only. None of them blocks the corpus already
produced.

### 2026-11-30 — new items adopted

Owner resolution of the post-LIVE-2 findings:

- **D-13 resolved: drop `power_systems` from the production profile.** Removed
  from `configs/production_categories.yaml`; kept in `categories.yaml` as a
  documented empty-yield example. The production header records the deliberate
  divergence (and the java gate).
- **LIVE-3, LIVE-4, DOC-2 adopted** (recommended form):
  - `LIVE-3` — first-fenced-block extraction (code + tests + cycle; live re-run
    to measure the 499-record recovery).
  - `LIVE-4` — one WARNING when every rank source returns zero candidates.
  - `DOC-2` — a `quarantine_semantics` manifest note (event count vs deduped
    queue depth).
- CI at the LIVE-2 record commit `6b4143c`: **green** (run `46338662645`).

### 2026-11-30 — LIVE-3 done (live re-run recorded)

- `LIVE-3` implemented, QAQC PASS, auditor **APPROVE** with 0 required changes:
  `_strip_code_fence` now extracts the first fenced block when prose precedes it;
  the LIVE-1 wrapping rule still wins; no pair -> byte-identical.
- Gate: 631 passed / 1 skipped, pyflakes 0, probes 0/13, tree audit PASS,
  falsification 12F/0P at `18b301d`; CI runs on the commit.
- Evidence that shaped expectations: a 40,000-input differential found **0**
  changes outside the intended class; on the real corpus only **2** stored
  records change (both then fail parsing, so no corrupt harvest). Realistic
  recovery is **~280 unique records**, not the 499 event headline.
- Recorded limitation (for the future `code_fence_policy`): a flush-left fenced
  docstring inside real code can be extracted and truncated — fresh but lossy.
- Live re-run recorded: corpus **13,009 → 13,657 (+648)**, quarantine queue
  **4,745 → 4,539**, prose+fence quarantine events **691 → 69**. The two
  single-record drops are the auditor-predicted class (changed to a parse-failing
  body, never a corrupt harvest). CI green on the task commit (`46347064213`).
- Next: the LIVE-4 + DOC-2 cycle.

### 2026-11-30 — LIVE-4 + DOC-2 done; NEAR-1 measured

- `LIVE-4` + `DOC-2` implemented, QAQC PASS, auditor **APPROVE** (0 required
  changes; two commit-gate doc rewords applied). Gate: 637 passed / 1 skipped,
  pyflakes 0, probes 0/13, tree audit PASS; falsification 6F/0P at `5412a79`.
  The one out-of-fence edit (`tests/test_remediation_r9.py`, additive key-order
  pin) was accepted by both gates as forced by DOC-2.
- `NEAR-1` measured the 13,657-record corpus (`qa_qc/reports/NEAR-1_corpus_measurement.md`):
  **272 near-duplicate pairs** (94 at J ≥ 0.9), **69 of them cross-split**. The
  exact-content guarantee is intact; this is A-1 residual 1, now quantified.
  **Correction (2026-11-30):** the first write-up implied all 69 were formatting
  variants; the measured decomposition is **9 canonical-key + 60
  token-differing** (13 at J ≥ 0.9, 2 at ≥ 0.95).
- **NEAR-2** (canonical split ownership) closed the 9 formatting pairs to **0**
  with no record loss. The 60 token-differing pairs need approximate
  ownership; **NEAR-3 is scheduled** (choose T = 0.9 or 0.95 deliberately).
  A broader exact key over-merges 1,725 records (QAQC), so it is rejected.

### 2026-11-30 — HYG-1 done; TEST-1 in progress

- **HYG-1 complete**: the seven tracked files that carried CRLF in the working
  tree were rewritten to LF; their blobs were already LF, so `git` reports no
  content change and `CR = 0` now holds for all of them (the `tree_audit` INFO
  class is gone).
- LIVE-4 evidence artifacts (QAQC/auditor ad-hoc probes) committed.
- **TEST-1 complete** (2 iterations): five subprocess pins, including the
  re-confirm pin that catches a sentinel neutered to an unconditional
  `sys.exit(0)` — a blind spot the auditor found in iteration 1 and the final
  gate verified with independent mutants. Suite **642 passed / 1 skipped**;
  pyflakes 0; probes unchanged; probe and module hash-identical to HEAD.
- **NEAR-2 complete** (3 iterations): canonical-content split ownership
  (schema v6, first-owner-wins, no record loss). Same-canonical-key cross-split
  pairs **9 → 0**; the 60 token-differing residual is documented below.
  Iteration 3 fixed a real Python 3.11 CI failure (the lenient 3.11 tokenizer
  emits non-whitespace `ERRORTOKEN`s where 3.12+ raises; the fallback is now
  explicit). Suite **662 passed / 1 skipped** (3.14); 661/2 on 3.11 (same 663
  collected; the extra skip is a pre-existing 3.12+ gate).
- **Documented limitation (NEAR-3 input):** canonical keys are
  **per-interpreter** — PEP 701 f-string tokenization and 3.11 CR leniency make
  253 AST-valid records (~1.85%) key differently on 3.11 vs 3.14. The live DB
  and staging are environment-local; the production runtime is 3.14; the leak
  closure is per-interpreter. Also: the token path of comment-only code and the
  fallback of whitespace-only text both hash the *empty join*, so the two key
  spaces are not fully disjoint (benign on 3.14; the amplifier of one 13-member
  false-merge group under a 3.11 view). NEAR-3 should consider path-tagged
  hashing (which re-keys the owners table and needs its own migration).
- Remaining adopted work: **`SPLIT-1`** (module split, next dedicated session),
  **`NEAR-3`** (approximate ownership for the 60 residual pairs), and the four
  QA category passes (running next). `JAVA-1` remains the gate for java.

### 2026-11-30 — final decisions (owner)

| Item | Resolution | Consequence |
|---|---|---|
| **SPLIT-1** | **Next dedicated session** | The 5,899-line split (design B, one stage per commit) gets its own cycle and rollback window; the current endpoint stays stable |
| **NEAR-2** | **Implement now; acceptance re-scoped 2026-11-30** | Canonical-content split ownership (first-owner-wins, no record deletion); acceptance = **0 same-canonical-key cross-split pairs** (the 9 formatting pairs); the 60 token-differing residual is documented and handed to **NEAR-3** |
| **QA categories** | **Run all four now** | physics, chemistry, biology, electrical on `configs/production_categories.yaml`; passthrough freshness documented; run **after** NEAR-2 lands so every pass uses one code state |
| **JAVA-1** | Unchanged gate | java is not run until a built-in freshness check exists |

Ordering note: NEAR-2 precedes the QA passes deliberately — a live harvest must
not run while the module is being edited, and all four passes should be produced
by the same code state.

### 2026-11-30 — QA passes complete; new finding LIVE-5

All four QA passes ran on `0.9.0-live6`, one category per run, exit 0:

| Category | Corpus (train/eval) | Harvested | Rejected | Blocked | Empty | Dup-only | Load-error |
|---|---|---|---|---|---|---|---|
| physics | 4,519 (4,080/439) | 13 | 10 | 5 | 0 | 0 | 32 |
| chemistry | 4,292 (3,894/398) | 17 | 10 | 3 | 0 | 0 | 30 |
| biology | 3,745 (3,446/299) | 17 | 5 | 3 | 1 | 0 | 34 |
| electrical | 2,992 (2,713/279) | 7 | 0 | 1 | 1 | 3 | 18 |

Project corpus: **29,205 records** (python 13,657 + QA 15,548). QA freshness is
the documented passthrough (unverified text); quarantine is 0 by construction.

**LIVE-5 — DONE 2026-11-30** (2 iterations, auditor APPROVE). A shared opener
falls back to the first available split and/or config, config-aware, ≤3 opens,
recording the choice in `schema_json`. Live re-qualification: **`LOAD_ERROR`
121 → 23** (98 recovered, 81%), corpus **29,205 → 30,237 (+1,032)**; 59 of the
recovered datasets were duplicate-only, 11 became new `HARVESTED`. The remaining
23 are genuinely unusable (PDF/video decoders, no data files, cast/decode) — a
deployment choice, not a code defect.
