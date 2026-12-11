# ERRATUM-1 iteration 1 — QAQC report

## 1. Header

- **Task:** ERRATUM-1 — docs errata F-1..F-4 + superseded banner
- **Role:** QAQC · **Mode:** A (repo access) · **Date:** 2026-12-11
- **Handoff base:** `4917f48` · **HEAD at return:** `a45645e`
- **Working tree at return:** 2 modified (`PROJECT_STATE_HANDOFF.md`,
  `docs/PROJECT_STATE_HANDOFF_2026-12-10.md`), 5 untracked
  (`qa_qc/reports/ERRATUM-1_iter1_coder.md`, this report, and my 3 evidence scripts)
- **Binding inputs read in full:** `handoffs/ERRATUM-1_qaqc_handoff.md`,
  `handoffs/ERRATUM-1_coder_handoff.md`, `qa_qc/reports/ERRATUM-1_iter1_coder.md`,
  `qa_qc/reports/HANDOFF-2026-12-10_architect_review.md` (read-only, unmodified),
  `handoffs/README.md` §7.6/§9.
- **Fences respected:** no source/test/probe/config file and neither task document
  was modified by me; no commits; no `git stash`; nothing written outside
  `qa_qc/reports/`; `harvested_datasets/` and `harvester_state.db` untouched.

---

## 2. Commands run + trimmed output

```
git rev-parse --short HEAD                → a45645e
git log --oneline -6                       → a45645e (QAQC gate issue) / 0b96c47 (ERRATUM-1 issue) /
                                            4917f48 (roster swap + architect review) / 1ba06fe (handoff doc)
git status --porcelain                    → " M PROJECT_STATE_HANDOFF.md"
                                            " M docs/PROJECT_STATE_HANDOFF_2026-12-10.md"
                                            "?? qa_qc/reports/ERRATUM-1_iter1_coder.md" (+ my 3 evidence files)

git diff --numstat 4917f48                 → 2    0  PROJECT_STATE_HANDOFF.md
                                            60   8  docs/PROJECT_STATE_HANDOFF_2026-12-10.md
                                            221  0  handoffs/ERRATUM-1_coder_handoff.md
                                            589  0  handoffs/ERRATUM-1_qaqc_handoff.md
git show --numstat --format="" 0b96c47     → 221 0 handoffs/ERRATUM-1_coder_handoff.md
git show --numstat --format="" a45645e    → 589 0 handoffs/ERRATUM-1_qaqc_handoff.md
git diff --name-only 4917f48 HEAD         → handoffs/ERRATUM-1_coder_handoff.md
                                            handoffs/ERRATUM-1_qaqc_handoff.md
   → the two handoff paths are the architect's issue commits, not coder work.

python -m pytest tests -q                 → "990 passed, 1 skipped in 115.16s (0:01:55)"  exit 0
python -m pyflakes gemma_dataset_harvester.py tests qa_qc/probe_findings.py
                                           → (no output)  exit 0
python qa_qc/probe_findings.py --expect-fixed
                                           → "PROBES COMPLETE: 0/13 suspected defects confirmed."
                                             "SENTINEL: all probes fixed (0 confirmed) - exit 0"  exit 0
python qa_qc/probe_findings.py            → 13 × [INFO] lines, "0/13 suspected defects confirmed."  exit 1
                                             (default exit code is NOT a gate — handoffs/README.md §9)
python qa_qc/tree_audit.py --expect "PROJECT_STATE_HANDOFF.md,docs/PROJECT_STATE_HANDOFF_2026-12-10.md" \
     --allow-untracked "qa_qc/reports/ERRATUM-1_iter1_coder.md,..." → TREE AUDIT: PASS (exit 0)
   [1] SCOPE            tracked modified : 2 (expected 2) → PASS ; untracked 3 (all allowed) → PASS
   [2] BYTE-IDENTITY    checked 707 tracked file(s); the only changes are the 2 declared file(s) → PASS
   [3] EOL              checked 5 text file(s), 0 binary skipped → PASS
```

---

## 3. Per-criterion table

| # | Verdict | Evidence (observed) |
|---|---|---|
| A1 | **MET** | `git show --numstat --format="" 41043e0` → exactly one pre-existing test file `tests/test_remediation_r14.py` **78/31**; the other 28 paths are new (2 handoffs, `qa_qc/cycle_log.md` +12/0, 6 reports, 19 logs — all 0 deletions). `git show --numstat --format="" ef1dfbc -- tests/test_kaggle_source.py` → **69/2** (AST rewrite); `git log -1 --format=%B ef1dfbc` contains "(AST import-contract rewrite, D2)" and "Auditor APPROVE, D1/D2 ratified"; `git grep -n "def test_module_has_no_kaggle_import_text" ef1dfbc~1 -- tests/` → `ef1dfbc~1:tests/test_kaggle_source.py:552` (existed pre-rewrite). Doc §5.4 item 1 (doc:175-182) now reads "**KAGGLE-2 (deviation D2, commit `ef1dfbc`)**", quotes the cycle log verbatim ("D2 — `test_module_has_no_kaggle_import_text` rewritten (same id)", cycle_log.md:524) and states R14-FLAKE-1 (`41043e0`) "touched only `tests/test_remediation_r14.py`". Justification preserved ("the original KAGGLE-1 substring ban became impossible when a guarded import was mandated") — corroborated by the rewritten test's docstring "KAGGLE-2 contract (supersedes the KAGGLE-1 substring ban)". |
| A2 | **MET** | `git grep -n -i officer 4917f48` → 3 files only: `docs/PROJECT_STATE_HANDOFF_2026-12-10.md:183` (the claim itself), `qa_qc/cycle_log.md:599` (the review record), `qa_qc/reports/HANDOFF-2026-12-10_architect_review.md:55,56,134`. `git log --all --grep officer` → empty. Working tree: the only remaining hits in the document are quoting/refuting contexts (doc:197 withdrawal sentence, doc:352 E-2 row); my full-tree byte scan (714 files, all extensions, excluding `.git/` and `harvested_datasets/`) found **zero** hits in any of the **28** KAGGLE-3 artefacts (handoffs, reports, logs, JSON) — `officer=False` for all. The retained parenthetical is byte-faithful: doc quote ≡ cycle_log.md:538 inner text, whitespace-normalised `True`, both with 2× U+2014 and 4× hyphen-minus (identical codepoint profile). |
| A3 | **MET** | Survey: `qa_qc/cycle_log.md:540` "## DESIGN RECORD — interim / task-architect layer — 2026-12-07"; `:546` "**Live survey finding (context):** Kaggle does not carry prose/SE/PM/documentation corpora — searches for those domains return tabular ML datasets…". Smoke: `live/LIVE_RUN_NOTES.md:378` "## 2026-12-08 — Kaggle pinned-read smoke (mirror of the HF smoke)"; `:389` "Result \| exit 0; **1 checked, 1 harvested, 50 records (45 train / 5 eval), 18 quarantined**"; `:450-451` "The HF smoke corpus (288 distinct content hashes) and the Kaggle harvest (68) share **0** hashes — Kaggle contributed unique content, not a mirror." Commit `53ca89b` = "live: add the Kaggle pinned-read smoke …" touches `live/LIVE_RUN_NOTES.md` (+78/−1). Owner-ruling search ("owner judgement|owner ruling|low value|keep for option") over cycle log, live notes, the 5 plan files and the ops repo → the only hits are cycle_log.md:599 (the review's own F-3 record) and unrelated owner rulings on header overlaps; **no owner ruling on Kaggle's value exists**. Doc:288 states exactly that and labels the claim "the issuing agent's assessment … treat it as an [O]-class claim with no [O] evidence until the owner rules". |
| A4 | **MET** | `git -C C:\Git\DatasetHarvester_Ops rev-parse --short HEAD` → `e4395d9`; `git status --porcelain` → empty (clean); `rev-list --count origin/master..master` → **0**; `rev-list --count master..origin/master` → **0**. The review's 2026-12-10 verification is recorded (architect review §1 "Ops state" row = MATCH). Doc:286 states local+GitHub, `e4395d9`, in-sync, both dates, and the precise residual ("one git lineage, no independent backup beyond GitHub"; private/internal publication class governs further copies) — matching review F-4.2 and doc §7 "Publication class \| Private / internal". |
| A5 | **MET** | `C:\Git\Corpus Architect\docs\CONTRACT.md:50` "## 3. Division of judgement" with the table assigning mechanical concerns (licence permitted, split integrity, provenance pinned, format readable) to **Harvester** and judgement concerns (relevance, quality, yield, category selection) to **Corpus Architect**; `:233` "### 9c. Criteria and the test-suite gap (2026-12-10)"; option 2 at `:265` "**Make test execution a real verifier** — execute `unit_tests` against `full_code` and use the pass rate as the measure." Doc:261-270 adds a nested note that is dated ("added 2026-12-11"), attributed ("the reviewing architect's position — an assessment, **not** an owner decision"), cites CONTRACT §3 and §9c option 2, and names the **sandboxing requirement**. |
| A6 | **MET** | `qa_qc/reports/OUTSTANDING_ITEMS_2026-12-05.md:43-48`: "When building the next generation, check evaluation coverage against its requirements using materialized views. The 310 eligible biology rows currently land in `train` because the canonicalizer assigns their comment-prefixed QA prose an empty token key. The shipped views also contain **508 rows with that key, all in `train` (500 biology and 8 Python)**." Doc:289 reproduces 508 / 500 biology / 8 python, the empty canonical key, "all materialize in `train`", the next-generation coverage check, and cites that file §3. |
| A7 | **MET** | §12 "Errata (2026-12-11)" is the last section (doc:337-359), table rows E-1→F-1, E-2→F-2, E-3→F-3, E-4→F-4.2, E-5→F-4.4, E-6→F-4.3(a), E-7→F-4.3(b); authority cited as `qa_qc/reports/HANDOFF-2026-12-10_architect_review.md`; one-line pointer at doc:10 — after the header block (lines 1-8) and before "## 0." (line 14). History recoverable: `git show 1ba06fe:docs/PROJECT_STATE_HANDOFF_2026-12-10.md` still contains all four original passages ("auditor used \"officer audit\" once", "**R14-FLAKE-1** — one test (`test_module_has_no_kaggle_import_text`)", "Owner judgement: low value, keep for option", "the ops repo is the only copy") → all `True`; `git log --oneline -- docs/PROJECT_STATE_HANDOFF_2026-12-10.md` → only `1ba06fe` (no history rewrite). |
| A8 | **MET** | `git diff --numstat 4917f48 -- PROJECT_STATE_HANDOFF.md` → `2 0`. Root layout: line 1 title, line 2 blank, line 3 banner, line 4 blank, line 5 = the December 5 closeout paragraph — i.e. immediately after the title and before the December 5 paragraph, no other line touched. Banner content verified: "2026-11-29 state record" (root:9 "Document date \| 2026-11-29"), stale figures "6,440-line module, schema v6, 677 tests" (root:16-17) vs current tree (module 12,092 lines, `SCHEMA_VERSION = 10` at gemma_dataset_harvester.py:805, 990 tests) → the staleness claim is true; relative links resolve (`docs/PROJECT_STATE_HANDOFF_2026-12-10.md`, `qa_qc/reports/HANDOFF-2026-12-10_architect_review.md`). |
| A9 | **MET** | `git status --porcelain` → exactly the 2 declared documents modified + the coder's untracked report (+ my own evidence files). `git diff --numstat 4917f48` lists 4 paths: the 2 documents + the 2 handoff files, which are the architect's issue commits (`0b96c47` +221, `a45645e` +589) — not coder work. All other tracked files content-identical: `git diff --name-only 4917f48` → only those 4; `qa_qc/tree_audit.py` byte-identity over 707 tracked files → PASS. CR = 0 in both modified files (byte scan: `docs/…` 20,523 B, CR=0, LF=359, utf8-OK; root 49,022 B, CR=0, LF=704, utf8-OK; coder report 23,749 B, CR=0). |
| A10 | **MET** | pytest **990 passed, 1 skipped in 115.16 s**, exit 0. pyflakes (module + tests + probe) **exit 0**, no output. Sentinel `0/13`, exit 0. Default probes `0/13`, exit 1 — all 13 lines `[INFO]`, none confirmed. Corpus-neutrality confirmed: the two modified files are read by no test or probe (`Select-String tests\*.py 'PROJECT_STATE'` → no matches) and no tracked source/test file differs from `4917f48`. |
| A11 | **MET** | Full diff of both documents swept sentence-by-sentence (60 added / 8 deleted lines; the 8 deletions are exactly the 4 replaced passages, so the §12 closing sentence "No other statement in this document was altered by the erratum" is TRUE). Every added factual claim was traced to a primary source (table above). Two assessments are explicitly labelled: the issuing agent's Kaggle assessment (doc:288, "[O]-class claim with no [O] evidence") and the architect's position (doc:261-270, "an assessment, **not** an owner decision"). No new owner decision and no new owner ruling was introduced; the document records only that no owner ruling exists. The "corrections are added, not edited" convention quoted in §12 is the document's own §5.3 rule (doc:169). No probe-specific special-casing, no swallowed exception, no behaviour change — the change set is two Markdown documents. |

---

## 4. Firsthand checks (handoff §5, items 1–10)

### 4.1 — A1/E-1 attribution (load-bearing) — PASS

```
git show --numstat --format="" 41043e0
  299 0  handoffs/R14-FLAKE-1_coder_handoff.md
  218 0  handoffs/R14-FLAKE-1_qaqc_handoff.md
   12 0  qa_qc/cycle_log.md
  290 0  qa_qc/reports/R14-FLAKE-1_coder_notes.md
  140 0  qa_qc/reports/R14-FLAKE-1_iter1_audit.md
   64 0  qa_qc/reports/R14-FLAKE-1_iter1_bodydiff.py
   87 0  qa_qc/reports/R14-FLAKE-1_iter1_mutation_probe.py
  236 0  qa_qc/reports/R14-FLAKE-1_iter1_qa.md
   43 0  qa_qc/reports/R14-FLAKE-1_iter1_runlog.py
  + 19 × qa_qc/reports/logs/R14-FLAKE-1_iter1_*.log   (all 0 deletions)
   78 31 tests/test_remediation_r14.py
git show --numstat --format="" 41043e0 -- tests/   → 78 31 tests/test_remediation_r14.py   (only test path)
```

My own category breakdown of the 29 paths: **handoffs = 2, cycle_log = 1 (+12/0), reports = 6, logs = 19,
test file = 1**. Every non-test path is a new file with 0 deletions — exactly the cycle-log entry
`cycle_log.md:497` "- **Files:** `tests/test_remediation_r14.py` only (+78/-31). No source, conftest,
config, or dependency change."

**Rule on the known §4.1 parenthetical miscount (handoff §5 item 1):**
the coder report §4.1 breaks the 28 non-test paths down as "(2 handoffs, 5 reports, 18 logs,
cycle_log +12)" — that enumerates **26**, against its own "remaining 28 paths", and undercounts
reports by 1 (6, not 5) and logs by 1 (19, not 18). The architect's count (2 handoffs, 6 reports,
19 logs, + cycle_log) is the correct one; my own count above reproduces it exactly.
**Disposition: ACCEPT-AS-OBSERVATION (non-blocking).** Reasons, with evidence:
(a) the *substantive* A1 claim — exactly one pre-existing test file changed, every other path a
new, purely additive handoff/evidence artifact — is **true** and I reproduced it firsthand;
(b) the miscount is an **under-count of evidence categories**, not an over-claim of substance, and it
enters **neither** task document (doc E-1 says "all other paths in the commit are new
handoff/evidence artifacts" — no per-category breakdown, so no false canonical sentence results);
(c) the coder's §2 block ("+ 28 purely-additive handoff/evidence/log paths (`qa_qc/cycle_log.md` +12,
rest 0 deletions)") **is** correct — the defect is confined to one parenthetical in §4.1;
(d) the correction the erratum is judged on (§5.4 item 1 / E-1) is exact. Recorded for the
auditor as a report-accuracy defect in the coder's report only.

### 4.2 — A2/E-2 officer claim — PASS

- Base: `git grep -n -i officer 4917f48` → 3 files (`docs/…:183`, `qa_qc/cycle_log.md:599`,
  `qa_qc/reports/HANDOFF-2026-12-10_architect_review.md:55,56,134`). `git log --all --grep officer`
  → empty.
- Working tree: the live assertion is gone from §5.4 item 4; the surviving occurrences in the
  document are a withdrawal sentence (doc:197) and the E-2 errata row (doc:352) — both
  quoting/refuting contexts.
- Full-tree byte scan (`qa_qc/reports/ERRATUM-1_iter1_qa_scan2.py`): 714 files scanned, **28**
  KAGGLE-3-named artefacts (3 handoffs, 5 reports, 20 logs) → `officer=False` for every one.
- Byte fidelity of the retained parenthetical (`qa_qc/reports/ERRATUM-1_iter1_qa_scan3.py`):
  doc inner text ≡ cycle_log.md:538 inner text, whitespace-normalised `True`; both use 2× U+2014
  em-dashes and 4× hyphen-minus; raw cycle-log bytes confirm `b"\xe2\x80\x94"` present.

### 4.3 — A3/E-3 Kaggle value — PASS

Read the corrected row (doc:288); verified the survey citation, the smoke citation and the
**absence** of any recorded owner ruling (cycle log, live notes, `KAGGLE_IMPLEMENTATION_PLAN.md`,
`LIVE_WORK_PLAN.md`, `REMEDIATION_PLAN.md`, `COMPLETION_SUBPLAN.md`, `MODULE_SPLIT_PLAN.md`, and
the ops repo — the ops repo contains no `.md` mentioning Kaggle at all). Precision note: the
zero-overlap measurement compares the **Kaggle harvest (68 records = 50 harvested + 18
quarantined)** against the HF smoke's 288 distinct hashes; the 50 harvested records are a subset,
so "50 records with zero content-hash overlap" is true, and it is the identical pairing the
architect review F-3 and criterion A3 use.

### 4.4 — A4/E-4 ops sync — PASS (repo reachable)

`e4395d9`, clean tree, `origin/master..master` = 0, `master..origin/master` = 0.

### 4.5 — A5/E-5 CONTRACT anchors — PASS

CONTRACT.md:50 (§3 table) and :233/:265 (§9c option 2) read in full; the inserted note is
attributed, dated, labelled an assessment and explicitly "**not** an owner decision", and names the
sandboxing requirement (doc:261-270).

### 4.6 — A6/E-6 biology constraint — PASS

OUTSTANDING_ITEMS_2026-12-05.md:43-48 confirms 508 / 500 biology / 8 Python, empty canonical key,
all in `train`, and the next-generation coverage instruction (doc:289).

### 4.7 — A7 errata table / pointer / recoverability — PASS

§12 present and last; E-1..E-7 → F-1..F-4 mapping verified; authority cited; pointer at doc:10
(between the header block and "## 0." at doc:14); `1ba06fe` still holds the four original
passages; no history rewrite.

### 4.8 — A8 root banner — PASS

+2/0; placed at root:3 between the title (root:1) and the December 5 paragraph (root:5); every
other line of the root document is byte-identical to `4917f48`.

### 4.9 — A9/A10 scope, byte-identity, EOL, battery — PASS

`qa_qc/tree_audit.py` → TREE AUDIT: PASS (scope PASS, byte-identity PASS over 707 tracked files,
EOL PASS). Battery: pytest 990 passed / 1 skipped (exit 0), pyflakes exit 0, sentinel 0/13 exit 0,
default probes 0/13 exit 1 (not a gate).

### 4.10 — A11 truthfulness sweep of the ENTIRE diff — PASS

Every added or altered sentence in both documents was checked against primary evidence; the
full sentence list and its sources are in §3 above. No false canonical sentence found; no
assessment presented as a record; no owner decision introduced. Two precision observations and one
report-accuracy defect are recorded in §8, none of them acceptance-blocking.

---

## 5. Scope / byte-identity / EOL / coverage

- **Scope:** CLEAN — `git status --porcelain` = the 2 declared documents modified; the only other
  paths in `git diff --numstat 4917f48` are the two architect issue commits
  (`handoffs/ERRATUM-1_coder_handoff.md` +221, `handoffs/ERRATUM-1_qaqc_handoff.md` +589), both
  confirmed to be workflow/issue commits (`0b96c47`, `a45645e`), not coder work.
- **Byte-identity:** CLEAN — `git diff --name-only 4917f48` → 4 paths (2 docs + 2 handoffs);
  `qa_qc/tree_audit.py` byte-identity over 707 tracked files → PASS; no source, test, probe,
  config, `categories.yaml`, `configs/`, `qa_qc/cycle_log.md` or architect-review file touched.
- **EOL:** CLEAN — byte census: `docs/PROJECT_STATE_HANDOFF_2026-12-10.md` 20,523 B, CR=0, LF=359,
  CRLF=0, UTF-8 decodable; `PROJECT_STATE_HANDOFF.md` 49,022 B, CR=0, LF=704, CRLF=0, UTF-8
  decodable; `qa_qc/reports/ERRATUM-1_iter1_coder.md` 23,749 B, CR=0.
- **Coverage:** N/A (docs-only; no statement/executable change).
- **Corpus neutrality:** the two documents are read by no test or probe
  (`Select-String tests\*.py 'PROJECT_STATE'` → no matches) and no tracked code path differs from
  `4917f48`; the battery reproduces the base counts exactly.

---

## 6. Falsification results

Worktree falsification is N/A (no tests added or changed; no worktree needed). The docs-only
analogue mandated by handoff §4 was performed:

1. **Claim re-verification** — each corrected claim was re-derived from primary sources
   (git history, cycle log, live notes, outstanding items, CONTRACT.md, the ops repo) before
   being ruled on; see §4.1–4.10. The load-bearing A1 claim was falsified-attempted and survived
   (`git show --numstat 41043e0 -- tests/` → one file; `ef1dfbc~1` → the test existed pre-rewrite).
2. **Corpus neutrality** — the mandatory battery reproduces 990 passed / 1 skipped, pyflakes 0 and
   sentinel 0/13 on the final tree, with zero tracked code differences vs `4917f48`.
3. **Withdrawal completeness** — the "officer audit" string was hunted across the whole tree
   (714 files, all extensions): it survives only in documents that state or refute it.

One variance found against the **architect review** (already adjudicated by the architect, and
recorded in the coder's report): the review's "+109/−31" for `41043e0` is the combined `--stat`
bar width; `--numstat` gives **+78/−31**, matching the cycle log. The documents use +78/−31.

---

## 7. Failures (QAQC)

**None.** No battery item failed; no acceptance criterion A1–A11 is unmet; no existing test was
weakened, deleted, skipped or made vacuous; no scope drift; no false canonical sentence; no
assessment presented as a record or owner decision; EOL discipline intact; no overclaim in the
coder's report that bears on the task's substance (the single miscount is ruled non-blocking in
§4.1 above).

---

## 8. Open flags for the next role

1. **§5.4 item 1 exhaustiveness (judgment call, not a failure).** "R14-FLAKE-1 (`41043e0`) touched
   only `tests/test_remediation_r14.py`" is the A1-mandated wording; read literally it is over-broad
   (the commit adds 28 new evidence artefacts). The same sentence points to §12 E-1, which states
   the exhaustive numstat ("all other paths in the commit are new handoff/evidence artifacts"), and
   the architect has already adjudicated this ACCEPTED. I concur (no evidence to disagree), but a
   reader who reads only §5.4 item 1 gets the narrow statement — an optional one-line inline
   qualifier would remove the residual risk. Explicitly **not** a failure.
2. **Kaggle row number pairing (precision note).** "50 records" (LIVE_RUN_NOTES.md:389) is paired
   with the zero-overlap measurement made over the 68-record Kaggle harvest (:450). The statement
   is true (the 50 are a subset of the 68) and the pairing is the one mandated by A3 and used by
   review F-3. Optional precision improvement only.
3. **Pointer scope wording (precision note).** The doc:10 pointer says "findings F-1–F-4 … are
   applied inline and enumerated in §12"; F-4.1 ("§1 HEAD drift is self-referential, not a
   defect") required no correction, and the §12 table enumerates precisely which sub-items were
   applied. Not misleading in context (the table is the authoritative enumeration).
4. **Coder-report §4.1 parenthetical miscount** — recorded in §4.1 above (5 reports / 18 logs;
   the truth is 6 / 19; 26 enumerated vs the 28 stated). Ruled ACCEPT-AS-OBSERVATION. The
   auditor may wish to carry it forward as a report-accuracy note against the coder's report only;
   it does not affect the two documents or any acceptance criterion.
5. **§9 "Recommended audit focus" left unchanged** — correct and out of scope (architect
   adjudication (c)). I checked §9 and §10 for stale cross-references to the corrected facts:
   none found (item 1 now points auditors at KAGGLE-2, which is the correctly attributed task).
6. **Release-fingerprint re-computation not re-run here** — see UNVERIFIED below; the §12 preamble
   sentence is a statement *about the review*, which independently recomputed them on 2026-12-10,
   and I corroborated the recorded values from the ops repo's primary records.

---

## 9. === HANDOFF RETURN ===

```
=== HANDOFF RETURN ===
TASK: ERRATUM-1 — docs errata F-1..F-4 + superseded banner
ROLE: QAQC
ITERATION: 1
MODE: A (repo access)
BASE_COMMIT: 4917f48
HEAD_AT_RETURN: a45645e
TREE_AT_RETURN: 2 modified, 5 untracked
REPORT_PATH: qa_qc/reports/ERRATUM-1_iter1_qa.md
BATTERY:
  pytest:           PASS 990 passed, 1 skipped
  pyflakes:         PASS exit 0
  probes-default:   0/13 confirmed, exit 1
  probes-sentinel:  PASS exit 0
  scope:            CLEAN
  byte-identity:    CLEAN
  eol:              CLEAN
  coverage:         N/A (docs-only)
CRITERIA:
  A1  MET — §5.4 item 1 re-attributed to KAGGLE-2 D2 (ef1dfbc); git show --numstat 41043e0 -- tests/ = 78/31 for tests/test_remediation_r14.py only, 28 other paths new/0-deletions; ef1dfbc msg "(AST import-contract rewrite, D2)"; test existed at ef1dfbc~1:tests/test_kaggle_source.py:552; cycle-log D2 quote byte-exact (doc:175-182)
  A2  MET — base grep matched 3 files (doc:183, cycle_log.md:599, architect review 55/56/134); working tree leaves only quoting/refuting contexts (doc:197, doc:352); 0 hits in all 28 KAGGLE-3 artefacts; quoted parenthetical ≡ cycle_log.md:538 (U+2014 x2 both sides)
  A3  MET — survey cited (cycle_log.md:540/:546), smoke cited (LIVE_RUN_NOTES.md:378/:389/:450-451, commit 53ca89b); no owner ruling on Kaggle's value found in cycle log/live notes/plans/ops repo; row reclassified as issuer assessment (doc:288)
  A4  MET — ops repo e4395d9, clean, origin/master..master = 0 and master..origin/master = 0; residual "one git lineage, no independent backup beyond GitHub" (doc:286)
  A5  MET — CONTRACT.md:50 (§3 table) and :233/:265 (§9c option 2) verified; note dated 2026-12-11, attributed, labelled "an assessment, not an owner decision", names the sandboxing requirement (doc:261-270)
  A6  MET — OUTSTANDING_ITEMS_2026-12-05.md:43-48 confirms 508 rows (500 biology, 8 Python), empty canonical key, all in train, next-generation coverage check (doc:289)
  A7  MET — §12 Errata (2026-12-11) last section (doc:337-359), E-1..E-7 mapped to F-1/F-2/F-3/F-4.2/F-4.4/F-4.3(a)/F-4.3(b), authority = architect review; pointer doc:10 (after header block, before §0 at doc:14); 1ba06fe still holds all four original passages, no history rewrite
  A8  MET — root diff vs 4917f48 = 2/0; banner at root:3 between title (root:1) and December 5 paragraph (root:5); stale figures (6,440 / v6 / 677) are the root's own and are stale vs 12,092 lines / SCHEMA_VERSION=10 / 990 tests
  A9  MET — status = 2 declared docs modified + untracked coder report (+my evidence files); only other diff paths are the architect issue commits 0b96c47/a45645e; qa_qc/tree_audit.py scope/byte-identity/EOL all PASS; CR=0 in both docs
  A10 MET — pytest 990 passed/1 skipped (115.16 s) exit 0; pyflakes exit 0; sentinel 0/13 exit 0; default probes 0/13 exit 1 (13 INFO, none confirmed, not a gate)
  A11 MET — entire diff of both documents swept; every added sentence traced to a primary source; assessments labelled; no new owner decision; the 8 deletions are exactly the 4 replaced passages, so "No other statement in this document was altered" is true
FIRSTHAND:
  - 1  A1/E-1 attribution + §4.1 parenthetical ruling   PASS — numstat 78/31 one test file; my own breakdown 2 handoffs/1 cycle_log/6 reports/19 logs/1 test = 29; miscount (5/18) ruled ACCEPT-AS-OBSERVATION (report-accuracy only, no document affected)
  - 2  A2/E-2 officer grep + quote byte-fidelity        PASS — 3 files at base, 0 in 28 KAGGLE-3 artefacts, quote identical (U+2014 x2)
  - 3  A3/E-3 Kaggle citations + owner-ruling absence  PASS — survey, smoke, 53ca89b verified; no owner ruling found anywhere searched
  - 4  A4/E-4 ops sync both directions                  PASS — e4395d9, clean, 0 ahead / 0 behind
  - 5  A5/E-5 CONTRACT §3 / §9c + assessment labelling   PASS — anchors at :50/:233/:265 read in full
  - 6  A6/E-6 biology figures vs OUTSTANDING §3          PASS — 508 (500 biology, 8 Python), empty key, all train
  - 7  A7 errata table / pointer / 1ba06fe recoverability PASS — all four originals present at 1ba06fe
  - 8  A8 root banner +2/0 and placement                  PASS — root:3, no other line changed
  - 9  A9/A10 scope, byte-identity, CR, full battery      PASS — tree_audit.py PASS; pytest/pyflakes/probes as above
  - 10 A11 truthfulness sweep of the entire diff         PASS — no false sentence, no unlabelled assessment, no new owner decision
DISPOSITIONS:
  - report §4.1 parenthetical miscount   ACCEPT-AS-OBSERVATION — the breakdown "(2 handoffs, 5 reports, 18 logs, cycle_log +12)" enumerates 26 against its own "28 paths"; my count is 2/6/19 (architect's figures). It is an under-count of evidence categories in the coder's report only: the substantive A1 claim is true, the miscount appears in neither task document, and the coder's §2 block (+28 paths, cycle_log +12, rest 0 deletions) is correct. Non-blocking; recorded for the auditor.
FLAGS_FOR_AUDITOR:
  - §5.4 item 1's "touched only tests/test_remediation_r14.py" is A1-mandated wording, qualified by the inline pointer to §12 E-1's exhaustive numstat — architect adjudication (a) ACCEPTED, concurred; optional one-line inline qualifier (explicitly not a failure)
  - §8.3 Kaggle row pairs "50 records" (LIVE_RUN_NOTES.md:389) with the zero-overlap measurement over the 68-record harvest (:450) — statement is true (50 ⊂ 68) and matches A3 / review F-3; precision note only
  - doc:10 pointer says "findings F-1–F-4 … applied inline"; F-4.1 required no correction — §12 table is the precise enumeration; not misleading
  - §9/§10 contain no stale cross-reference to the corrected facts (verified by reading both sections)
UNVERIFIED:
  - §7 release-fingerprint artifact re-computation (3× zip SHA-256, frozen DB SHA-256, 30-entry SHA256SUMS) — ASSERTED (not executed here): the O: drive is absent from this environment; the values are corroborated by the ops repo's own primary records (release/R-2026-12-05.zip.sha256 = ddd286b7…, release/R-2026-12-05/MANIFEST.json frozen_db_sha256 = a46f5997…, RESTORED_LAYOUT.md:65-66) and were independently recomputed by the architect review on 2026-12-10
  - ops repo 584 LFS objects and Corpus-Architect b8f8474 state — ASSERTED (not executed): outside the erratum's changed sentences; Corpus-Architect HEAD b8f8474 with a clean tree was confirmed by me
VERDICT: PASS
=== END RETURN ===
```
