# QAQC Handoff — `ERRATUM-1` (iteration 1)

> **Execution mode:** MODE_A_REPO_ACCESS
> **Issued:** 2026-12-11 by the Architect (session model, alibaba-token-plan/qwen4-max)
> **Repo:** `C:\Git\Dataset Harvester`
> **Base commit (HEAD):** `0b96c47`
> **Working tree at issue:** DIRTY — expected change set:
> `docs/PROJECT_STATE_HANDOFF_2026-12-10.md` (modified, +60/−8),
> `PROJECT_STATE_HANDOFF.md` (modified, +2/0),
> `qa_qc/reports/ERRATUM-1_iter1_coder.md` (new, untracked)

---

## 1. Your role

You are **QAQC**: an independent verifier, deliberately a **different model family
from the coder** (coder: Qwen3.8 Flash; you: MiniMax M3.1 Flash). Your job is
skepticism, not repair.

- You must **not** modify source, test, probe, config, or the two task documents.
- You may write evidence scripts/reports only under `qa_qc/reports/`.
- Judge the documents and the evidence, not the coder's confidence.
- When in doubt, FAIL with specifics. The iteration budget exists for a reason.

---

## 2. Objective

**Task:** docs-only erratum applying findings F-1…F-4 of the independent architect
review (`qa_qc/reports/HANDOFF-2026-12-10_architect_review.md`) to
`docs/PROJECT_STATE_HANDOFF_2026-12-10.md`, plus a superseded banner on the root
`PROJECT_STATE_HANDOFF.md`.

**Binding contract:** `handoffs/ERRATUM-1_coder_handoff.md` — read it in full.
Its acceptance criteria A1–A11 are reproduced verbatim below.

**Acceptance criteria (verbatim from the coder handoff §2):**


> **A1 (F-1).** In `docs/PROJECT_STATE_HANDOFF_2026-12-10.md` Â§5.4 item 1, the AST
> rewrite of `test_module_has_no_kaggle_import_text` is attributed to **KAGGLE-2
> (deviation D2, commit `ef1dfbc`)**, not R14-FLAKE-1. The corrected text states
> that R14-FLAKE-1 (`41043e0`) touched only `tests/test_remediation_r14.py`. The
> existing justification (the substring ban became impossible once a guarded
> import was mandated; recorded, ratified) is preserved.
>
> **A2 (F-2).** Â§5.4 item 4 no longer asserts the unverifiable "officer audit"
> typo/correction event (no artifact exists anywhere in the repo). It keeps the
> documented fact: the KAGGLE-3 auditor pass was performed inline and recorded in
> the cycle-log entry rather than as a separate file (cycle log, KAGGLE-3 entry,
> final Evidence parenthetical).
>
> **A3 (F-3).** The Â§8.3 "Kaggle value uncertain" row no longer presents "low
> value, keep for option" as an owner judgement. It is reclassified as the
> issuing agent's assessment, states explicitly that **no owner ruling is
> recorded**, and cites the recorded facts: the 2026-12-07 live survey (Kaggle
> carries no prose/SE/PM/documentation corpora; cycle-log DESIGN RECORD
> 2026-12-07) and the 2026-12-08 pinned-read smoke (50 records, zero content-hash
> overlap with the HF smoke â€” real unique yield; commit `53ca89b`,
> `live/LIVE_RUN_NOTES.md`).
>
> **A4 (F-4.2).** The Â§8.3 "Single-copy ops tooling" row is corrected: the ops
> repo now exists locally AND on GitHub (`origin/master` in sync, verified
> 2026-12-10). The residual risk is stated precisely: one git lineage, no
> independent backup beyond GitHub; the private/internal corpus policy governs
> where further copies may go.
>
> **A5 (F-4.4).** The Â§8.1 "Test execution placement" bullet gains an attributed
> architect note (dated 2026-12-11, clearly NOT an owner decision): executing
> `unit_tests` is a deterministic check and therefore belongs in the harvester as
> a verifier under the division-of-judgement table (Corpus-Architect
> `docs/CONTRACT.md` Â§3); criteria selection and pass-rate interpretation stay
> with the Corpus Architect; executing untrusted harvested code introduces a
> **sandboxing requirement** that must be in the task design.
>
> **A6 (F-4.3).** The handoff surfaces the known biology eval-coverage
> constraint (new risk-table row or a short Â§8.4): 508 rows (500 biology, 8
> python) share an empty canonical key and all materialize in `train`; evaluation
> coverage must be checked when building the next generation. Cite
> `qa_qc/reports/OUTSTANDING_ITEMS_2026-12-05.md` Â§3.
>
> **A7.** A dated **"Errata (2026-12-11)"** section at the end of the handoff
> lists each correction (mapping to A1â€“A6 and findings F-1â€¦F-4) and cites
> `qa_qc/reports/HANDOFF-2026-12-10_architect_review.md` as the authority. A
> one-line pointer near the top (after the header block, before Â§0) tells a fresh
> reader the errata exist. The original text remains recoverable from git history
> (`1ba06fe`); do not rewrite history.
>
> **A8.** Root `PROJECT_STATE_HANDOFF.md`: insert a superseded banner immediately
> after the title line and before the December 5 closeout paragraph, marking the
> document historical and pointing to `docs/PROJECT_STATE_HANDOFF_2026-12-10.md`
> (with its 2026-12-11 errata) as the current state record. **No other line of
> the root document changes.**
>
> **A9.** Scope: exactly two modified files â€”
> `docs/PROJECT_STATE_HANDOFF_2026-12-10.md` and `PROJECT_STATE_HANDOFF.md` â€”
> plus your new report. Every other tracked file is content-identical to
> `4917f48`. CR = 0 in both modified files.
>
> **A10.** Battery unchanged (docs-only task; the battery proves corpus
> neutrality): pytest **990 passed, 1 skipped**; pyflakes exit 0; probe sentinel
> 0/13, exit 0.
>
> **A11.** Truthfulness: every corrected statement must be verified by you
> against repo evidence BEFORE writing it (commands/paths cited in your report).
> Introduce no new unsourced claims and no new owner decisions. Where a fact is
> an assessment rather than a record, label it as such.


---

## 3. Coder's report (verbatim)

The full report follows, reproduced byte-for-byte from
`qa_qc/reports/ERRATUM-1_iter1_coder.md`:

# ERRATUM-1 iteration 1 — CODER report

## 1. Header

- **Task:** ERRATUM-1 — docs errata F-1..F-4 from the architect review of
  `docs/PROJECT_STATE_HANDOFF_2026-12-10.md` + superseded banner on the root
  `PROJECT_STATE_HANDOFF.md`.
- **Role:** CODER · **Mode:** A (repo access) · **Date:** 2026-12-11
- **Handoff base:** `4917f48` · **Dispatch base / HEAD:** `0b96c47` (diff: the
  ERRATUM-1 handoff file only — verified corpus-neutral, no code paths touched).
- **Working tree at start:** clean (re-checked: `git status --porcelain` empty
  before edits; first battery below).
- **Binding inputs read in full before editing:** `handoffs/ERRATUM-1_coder_handoff.md`,
  `qa_qc/reports/HANDOFF-2026-12-10_architect_review.md` (READ-ONLY, unmodified).

## 2. Commands run + trimmed output

```
git rev-parse --short HEAD                → 0b96c47
git status --porcelain                    → (empty at start; clean tree)
git log --oneline -3                      → 0b96c47 / 4917f48 / 1ba06fe

git show --numstat 41043e0                → tests/test_remediation_r14.py  78  31
                                            + 28 purely-additive handoff/evidence/log paths
                                              (qa_qc/cycle_log.md +12, rest 0 deletions)
git show --stat 41043e0 | tail -1         → "29 files changed, 2139 insertions(+), 31 deletions(-)"
git show ef1dfbc -- tests/test_kaggle_source.py
                                          → numstat 69 2; def test_module_has_no_kaggle_import_text
                                            docstring "KAGGLE-2 contract (supersedes the KAGGLE-1
                                            substring ban)" ... AST-based body
git log -1 --format=%B ef1dfbc | grep D2  → "(AST import-contract rewrite, D2)."; "D1/D2 ratified"
git grep -n test_module_has_no_kaggle_import_text ef1dfbc~1 -- tests/
                                          → exists at tests/test_kaggle_source.py:552 pre-rewrite

git log --all --grep officer              → (no commits)
git grep -in officer 4917f48             → 3 files: docs/PROJECT_STATE_HANDOFF_2026-12-10.md:183,
                                            qa_qc/cycle_log.md:599 (the review record),
                                            qa_qc/reports/HANDOFF-2026-12-10_architect_review.md
Post-edit FULL-TREE scan (every file under the repo except .git/ and harvested_datasets/,
  all extensions incl. logs/jsonl) → "officer" appears in exactly 5 files: the corrected
  handoff (withdrawal notes), the ERRATUM-1 handoff + this report (quoting the finding),
  the architect review, and the review's cycle-log record. Zero hits in any KAGGLE-3
  evidence file (qa_qc/reports/KAGGLE-3*, logs, scripts).

Select-String qa_qc/cycle_log.md 'test_remediation_r14.py` only'
                                          → L497: "Files: `tests/test_remediation_r14.py` only (+78/-31)"
Select-String qa_qc/cycle_log.md 'D2 .*test_module_has_no_kaggle_import_text'
                                          → L524: "D2 - `test_module_has_no_kaggle_import_text` rewritten (same id)"
Select-String qa_qc/cycle_log.md 'auditor pass for KAGGLE-3'
                                          → L538 (inside Evidence line): "(The auditor pass for KAGGLE-3 was
                                            performed inline - battery re-run, D1 fixture diff, increment
                                            falsification, and the two adjusted-test reviews - and is recorded
                                            in this entry; no separate `KAGGLE-3_iter1_audit.md` was written.)"
                                            (byte-checked: separators are U+2014 em-dashes)
Select-String qa_qc/cycle_log.md 'survey|no prose'
                                          → L546 (DESIGN RECORD 2026-12-07, L540): "Kaggle does not carry
                                            prose/SE/PM/documentation corpora - searches ... return tabular
                                            ML datasets ..."

Select-String live/LIVE_RUN_NOTES.md 'Kaggle'
                                          → L378 section "2026-12-08 — Kaggle pinned-read smoke";
                                            L389 Result: "exit 0; 1 checked, 1 harvested, 50 records
                                            (45 train / 5 eval), 18 quarantined";
                                            L450-451: HF smoke (288 distinct content hashes) and Kaggle
                                            harvest (68) "share **0** hashes - Kaggle contributed unique
                                            content, not a mirror"
git log --oneline -1 53ca89b              → "live: add the Kaggle pinned-read smoke (mirror of the HF smoke) + run findings"
git show --stat 53ca89b                   → live/LIVE_RUN_NOTES.md | 79 ++++...

git -C C:\Git\DatasetHarvester_Ops rev-parse --short HEAD            → e4395d9
git -C C:\Git\DatasetHarvester_Ops rev-list --count origin/master..master → 0
git -C C:\Git\DatasetHarvester_Ops rev-list --count master..origin/master → 0

Select-String qa_qc/reports/OUTSTANDING_ITEMS_2026-12-05.md (§3 "What remains", L43-48)
                                          → "The 310 eligible biology rows currently land in `train`
                                            because the canonicalizer assigns their comment-prefixed QA
                                            prose an empty token key. The shipped views also contain 508
                                            rows with that key, all in `train` (500 biology and 8 Python)."
Select-String 'C:\Git\Corpus Architect\docs\CONTRACT.md' '^## 3|^### 9c'
                                          → L50 "## 3. Division of judgement" (mechanical rows owned by
                                            Harvester; judgement rows by Corpus Architect);
                                            L233 "### 9c. Criteria and the test-suite gap (2026-12-10)",
                                            option 2 "Make test execution a real verifier"

Select-String tests\*.py 'PROJECT_STATE'  → no matches (banner/errata cannot break tests or probes)
```

## 3. Per-criterion table

| # | Verdict | Evidence |
|---|---|---|
| A1 | MET | §5.4 item 1 now reads "**KAGGLE-2 (deviation D2, commit `ef1dfbc`)**" and states R14-FLAKE-1 (`41043e0`) "touched only `tests/test_remediation_r14.py`"; doc lines 175-182. Verified by `git show --numstat 41043e0` (single changed test file, +78/−31) vs `git show ef1dfbc -- tests/test_kaggle_source.py` (+69/−2 AST rewrite), cycle_log.md:497/:524, ef1dfbc message "(AST import-contract rewrite, D2)". Original justification (substring ban impossible; recorded, ratified) preserved. |
| A2 | MET | §5.4 item 4 no longer asserts the "officer audit" typo event; it keeps the inline-auditor fact with the verbatim cycle-log parenthetical (doc lines 190-198; cycle_log.md:538). "Officer" exists in no KAGGLE-3 artifact: `git log --all --grep officer` empty; `git grep -in officer 4917f48` matched only the handoff line itself, the review, and the review's cycle-log record (§2 block above). |
| A3 | MET | §8.3 Kaggle row reclassified: "**'Low value, keep for option' is the issuing agent's assessment; no owner ruling on Kaggle's value is recorded**" and cites the 2026-12-07 survey (cycle_log.md:546 DESIGN RECORD 2026-12-07) and the 2026-12-08 smoke — 50 records, zero content-hash overlap (`live/LIVE_RUN_NOTES.md`:389/:450, commit `53ca89b`). Doc line 286. |
| A4 | MET | §8.3 ops row: "the ops repo now exists locally **and** on GitHub: local `master` `e4395d9` in sync with `origin/master` (verified 2026-12-10 in the architect review; re-checked 2026-12-11: 0 ahead / 0 behind)"; residual = "one git lineage, no independent backup beyond GitHub", private/internal class governs further copies. Doc line 284. Re-check commands in §2 block. |
| A5 | MET | §8.1 bullet gains a nested architect note: dated 2026-12-11, labeled "the reviewing architect's position — an assessment, **not** an owner decision"; deterministic → harvester verifier per Corpus-Architect `docs/CONTRACT.md` §3; criteria selection + pass-rate interpretation stay with the Corpus Architect (§9c option 2); **sandboxing requirement** named. Doc lines 259-268. CONTRACT.md:50/:233 anchors verified. |
| A6 | MET | New §8.3 row "**Biology eval-coverage constraint**": 508 rows (500 biology, 8 python), empty canonical key, all materialize in `train`, coverage must be checked when building the next generation; cites `qa_qc/reports/OUTSTANDING_ITEMS_2026-12-05.md` §3 (source text at that file's lines 43-48). Doc line 287. |
| A7 | MET | §12 "Errata (2026-12-11)" appended (doc lines 333-357): E-1..E-7 mapped to F-1, F-2, F-3, F-4.2, F-4.4, F-4.3(a), F-4.3(b) (covering A1–A6 + the root banner A8), authority cited as `qa_qc/reports/HANDOFF-2026-12-10_architect_review.md`, `1ba06fe` recovery pointer included, no history rewritten. One-line pointer after the header block, before §0: doc line 10. |
| A8 | MET | Root `PROJECT_STATE_HANDOFF.md`: single blockquote banner inserted between the title (line 1) and the December 5 closeout paragraph; marks the document historical and points to `docs/PROJECT_STATE_HANDOFF_2026-12-10.md` with its 2026-12-11 errata. `git diff --numstat` = **2/0 — no other line changed** (full diff in §4.6). |
| A9 | MET | `git status --porcelain` = exactly the two documents modified (+ this untracked report). `git diff --numstat 4917f48` shows only the two documents (plus `handoffs/ERRATUM-1_coder_handoff.md` +221/0, which is the dispatch-base commit `0b96c47` itself, not coder work). All other tracked files byte-identical to `4917f48` (empty diff). CR=0 byte-scan both files (§5). |
| A10 | MET | Battery re-run post-edit: pytest **990 passed, 1 skipped** (exit 0, 140.63 s); pyflakes on module+tests+probe **exit 0**; sentinel **0/13 confirmed, exit 0**; default probes 0/13, exit 1 (per-line judgement only, not a gate); `--help` exit 0. §5. |
| A11 | MET | Every inserted fact was verified against repo evidence before writing (commands in §2, results in §4); assessments labeled as assessments (issuer's assessment in the Kaggle row; architect's position, "not an owner decision", in §8.1); no new owner decision introduced — the docs only record that none exists. Where the A1-mandated sentence "touched only tests/test_remediation_r14.py" could read as exhaustive, §12 E-1 qualifies it with the exact numstat (additive evidence paths). |

## 4. Firsthand checks

### 4.1 F-1 attribution (A1)

`git show --numstat 41043e0`: exactly one pre-existing test file changed —
`tests/test_remediation_r14.py` +78/−31; the remaining 28 paths are new files
with 0 deletions (2 handoffs, 5 reports, 18 logs, cycle_log +12). This matches
the cycle-log R14-FLAKE-1 entry verbatim ("**Files:** `tests/test_remediation_r14.py`
only (+78/-31). No source, conftest, config, or dependency change.").
`git show ef1dfbc -- tests/test_kaggle_source.py` contains the AST rewrite
(69 insertions / 2 deletions; def line unchanged, body replaced with the
"supersedes the KAGGLE-1 substring ban" AST contract); ef1dfbc's own commit
message says "(AST import-contract rewrite, D2)" and "D1/D2 ratified". The test
existed at `ef1dfbc~1` (substring form) — `git grep -n ... ef1dfbc~1` hit, so it
was rewritten in place under KAGGLE-2, not created then.
Note (variance against the architect review, no impact): the review cites
"(+109/−31)" for 41043e0; that is the combined `--stat` bar width (78+31=109).
`--numstat` gives +78/−31, matching the cycle log; the corrected text uses the
cycle-log numbers.

### 4.2 Officer claim (A2)

`git log --all --grep officer` → no commits mention it. `git grep -in officer`
at `4917f48` → only the handoff line making the claim, the review refuting it,
and the review's cycle-log record. Post-edit grep over tracked+untracked adds
only the ERRATUM-1 handoff and the corrected document's withdrawal notes. No
KAGGLE-3 report/log contains it. A Python full-tree byte-level scan (all files,
excluding `.git/` and `harvested_datasets/`) returned exactly 5 files, all of
them documents stating or refuting the claim — no KAGGLE-3 artifact contains
it. The inline-auditor fact retained is quoted
verbatim from `qa_qc/cycle_log.md` KAGGLE-3 Evidence line (byte-checked: the
separators are U+2014 em-dashes, matching the quotation inserted).

### 4.3 Kaggle value (A3)

Survey: `qa_qc/cycle_log.md`:540 "## DESIGN RECORD - interim / task-architect
layer - 2026-12-07", :546 "Live survey finding (context): Kaggle does not carry
prose/SE/PM/documentation corpora...". Smoke: `live/LIVE_RUN_NOTES.md`:378-389
("50 records (45 train / 5 eval)") and :448-453 ("share **0** hashes");
`53ca89b` ("live: add the Kaggle pinned-read smoke...") adds 79 lines to that
file. No owner ruling: consistent with the review's F-3 search (cycle log,
LIVE_RUN_NOTES, plans, ops records) — re-scan found none; the corrected row
states absence of the record rather than asserting an owner stance either way.

### 4.4 Ops sync (A4)

Live re-check today (not just trust-the-review): ops repo at `C:\Git\DatasetHarvester_Ops`,
HEAD `e4395d9`; `rev-list --count origin/master..master` = 0 and
`master..origin/master` = 0 → in sync both directions. Wording chosen to keep
the review's 2026-12-10 verification credited and my 2026-12-11 re-check dated.

### 4.5 CONTRACT anchors (A5) + biology constraint (A6)

`C:\Git\Corpus Architect\docs\CONTRACT.md`:50 "## 3. Division of judgement"
(table assigns mechanical concerns to Harvester, judgement to Corpus Architect);
:233 "### 9c. Criteria and the test-suite gap (2026-12-10)" — option 2 is
"Make test execution a real verifier", matching the note's "already recommends
this". `qa_qc/reports/OUTSTANDING_ITEMS_2026-12-05.md` §3 "What remains",
lines 43-48: "508 rows with that key, all in `train` (500 biology and 8
Python)" — the inserted risk row reproduces these numbers and the
"check evaluation coverage when building the next generation" instruction.

### 4.6 Root banner (A8)

Diff hunks against `4917f48`: `@@ -1,5 +1,7 @@` with exactly two added lines
(banner + blank). Title line, December 5 paragraph, and every other line are
untouched (`git diff --numstat` = `2 0`). The staleness figures quoted in the
banner (6,440-line module, schema v6, 677 tests) are the root document's own
lines 14-15; current figures (12,092 lines, v10, 990 tests) come from the
2026-12-10 handoff §1/§7, reproduced by the review.

### 4.7 No coupling to the battery

`Select-String tests\*.py 'PROJECT_STATE'` and probe file: zero matches — the
documents are not read by any test or probe; battery re-run confirms (§5).

## 5. Scope / byte-identity / EOL / coverage

- **Scope:** `git status --porcelain` → ` M PROJECT_STATE_HANDOFF.md`,
  ` M docs/PROJECT_STATE_HANDOFF_2026-12-10.md` (+ untracked this report).
  Nothing else. CLEAN.
- **Byte-identity vs `4917f48`:** `git diff --numstat 4917f48` lists only the
  two documents (plus the base-included `handoffs/ERRATUM-1_coder_handoff.md`
  221/0). Every other tracked file is content-identical. CLEAN.
- **EOL:** byte scan (PowerShell `[IO.File]::ReadAllBytes`): CR count = 0 in
  both modified files (docs/...: 20,230 bytes, 357 LF; root: 49,022 bytes,
  704 LF; final values after the E-2 wording refinement). Both decode as
  UTF-8 (python round-trip). CLEAN.
- **Battery (re-run verbatim on the FINAL tree, after every wording refinement):**
  `python -m pytest tests -q` →
  "990 passed, 1 skipped in 112.48s (0:01:52)", exit 0 (first post-edit run:
  990/1 in 140.63 s — identical counts).
  `python -m pyflakes gemma_dataset_harvester.py tests qa_qc/probe_findings.py`
  → exit 0 (no output). `python qa_qc/probe_findings.py --expect-fixed` →
  "PROBES COMPLETE: 0/13 suspected defects confirmed." +
  "SENTINEL: all probes fixed (0 confirmed) - exit 0", exit 0.
  `python qa_qc/probe_findings.py` (default) → 0/13, exit 1 (per-line judgement:
  all INFO, none confirmed; exit code not a gate per §2 auditor note).
  `python gemma_dataset_harvester.py --help` → exit 0.
- **Coverage:** N/A — docs-only task, no statement/executable change.

## 6. Falsification results

N/A per handoff §4 ("no tests are added or changed"). The docs-only analogue
performed instead: the mandatory battery re-run reproduced the base result
exactly (990/1, pyflakes 0, sentinel 0/13), proving corpus neutrality of the
edits; and each inserted claim was falsified-or-confirmed against primary
sources per §4, including one variance surfaced against the architect review
itself (41043e0 insertion count — §4.1 note).

## 7. Failures / findings

N/A for the CODER role. Open observations for the gate:

- The corrected §5.4 item 1 says R14-FLAKE-1 "touched only
  `tests/test_remediation_r14.py`" (A1-mandated wording, cycle-log wording);
  §12 E-1 carries the exhaustive numstat qualification. If the gate prefers a
  fully self-contained inline qualifier, that is a one-line follow-up.
- The corrected doc quotes the cycle-log parenthetical including its two
  adjusted-test reviews phrase; if QAQC wants the source-of-truth pointer only
  (no long quote), the quote can be shortened without losing A2.

## 8. Open flags for the next role

1. QAQC should independently re-run §4.1 (`git show --numstat 41043e0`,
   `git show ef1dfbc -- tests/test_kaggle_source.py`) — the A1 evidence is the
   load-bearing correction.
2. Re-run `git grep -i officer` at base and post-edit to confirm the withdrawal
   leaves no live assertion (only quoting/refuting contexts remain).
3. Ops sync check (§4.4) reaches a second local repo
   (`C:\Git\DatasetHarvester_Ops`); if the QAQC environment lacks it, treat the
   review's 2026-12-10 record plus my cited commands as the evidence chain.
4. The banner's stale/current figures are quoted from the two handoff docs
   themselves; no third repo needed to verify them.
5. §9 of the corrected handoff ("Recommended audit focus") was intentionally
   not modified — the errata are confined to F-1..F-4; whether §9 item 6 should
   mention the errata is an architect/owner choice, not coder scope.

## 9. Return

```
=== HANDOFF RETURN ===
TASK: ERRATUM-1 — docs errata F-1..F-4 + superseded banner
ROLE: CODER
ITERATION: 1
MODE: A (repo access)
BASE_COMMIT: 4917f48
HEAD_AT_RETURN: 0b96c47
TREE_AT_RETURN: 2 modified, 1 untracked
REPORT_PATH: qa_qc/reports/ERRATUM-1_iter1_coder.md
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
  A1  MET — §5.4 item 1 re-attributed to KAGGLE-2 D2 (ef1dfbc); numstat of 41043e0 verified (only changed test file tests/test_remediation_r14.py +78/−31); justification preserved (docs/PROJECT_STATE_HANDOFF_2026-12-10.md:175-182)
  A2  MET — officer-audit claim withdrawn inline; documented KAGGLE-3 inline-auditor pass kept with verbatim cycle-log parenthetical (cycle_log.md:538); full-tree byte scan: zero "officer" hits outside quoting/refuting documents (doc:190-198)
  A3  MET — Kaggle row reclassified as issuing agent's assessment, "no owner ruling is recorded", cites cycle_log.md:540/:546 (DESIGN RECORD 2026-12-07 survey) and LIVE_RUN_NOTES.md:389/:450 (50 records, zero shared content hashes; commit 53ca89b) (doc:286)
  A4  MET — ops row: local + GitHub in sync (re-checked 2026-12-11: 0 ahead / 0 behind), residual = one git lineage, no independent backup beyond GitHub, private/internal class governs copies (doc:284)
  A5  MET — §8.1 gains attributed architect note (2026-12-11, assessment, NOT an owner decision): deterministic → harvester verifier per Corpus-Architect CONTRACT §3; §9c option 2; criteria/pass-rate stay with Corpus Architect; sandboxing requirement named (doc:259-268; CONTRACT.md:50/:233)
  A6  MET — new §8.3 risk row "Biology eval-coverage constraint": 508 rows (500 biology, 8 python), empty canonical key, all materialize in train; cites OUTSTANDING_ITEMS_2026-12-05.md §3:43-48 (doc:287)
  A7  MET — §12 "Errata (2026-12-11)" appended with E-1..E-7 mapping findings F-1..F-4, authority = qa_qc/reports/HANDOFF-2026-12-10_architect_review.md, 1ba06fe recovery pointer; one-line pointer at doc:10 (after header block, before §0)
  A8  MET — root PROJECT_STATE_HANDOFF.md: banner inserted between title (line 1) and the December 5 paragraph; git diff --numstat vs 4917f48 = 2/0 — no other line changed
  A9  MET — git status: exactly the two declared documents modified (+ this untracked report); git diff --numstat 4917f48 lists nothing else; CR=0 in both files by byte scan
  A10 MET — battery reproduced: pytest 990 passed/1 skipped exit 0; pyflakes exit 0; sentinel 0/13 exit 0; default probes 0/13 exit 1 (not a gate); --help exit 0
  A11 MET — every inserted statement verified against repo evidence before writing (report §2/§4); assessments labeled as assessments; no new owner decision; one variance vs the architect review (+109/−31 vs +78/−31 for 41043e0) surfaced in report §4.1, numstat/cycle-log figure used
FILES_CHANGED:
  - docs/PROJECT_STATE_HANDOFF_2026-12-10.md — F-1..F-4 corrections inline (§5.4 items 1 and 4, §8.1 note, §8.3 two corrected rows + one new row), errata pointer after the header block, new §12 Errata (2026-12-11) (+60/−8)
  - PROJECT_STATE_HANDOFF.md — superseded banner after the title only (+2/−0)
  - qa_qc/reports/ERRATUM-1_iter1_coder.md — new (untracked): this evidence report
TESTS_ADDED: 0 (docs-only task)
APPROACH:
  F-1: §5.4 item 1 moved from R14-FLAKE-1 to KAGGLE-2 deviation D2 (ef1dfbc), with the
  firsthand numstat facts and the original substring-ban justification preserved. F-2: the
  unverifiable "officer audit" event is withdrawn inline while the documented KAGGLE-3
  inline auditor pass stays, quoted verbatim from the cycle log. F-3: the §8.3 Kaggle row
  is reclassified as the issuing agent's assessment with "no owner ruling is recorded" and
  both recorded facts (2026-12-07 survey, 2026-12-08 pinned-read smoke) cited. F-4: the ops
  row states the local+GitHub sync and the precise one-lineage residual; a biology
  eval-coverage risk row and the attributed §8.1 architect note (assessment only, sandboxing
  named) are added. A dated §12 errata table records E-1..E-7 with the review as authority,
  and the root document gets a banner pointing here as the current state record.
DEVIATIONS: NONE
RISKS_FOR_AUDITOR:
  - §5.4 item 1's A1-mandated "touched only tests/test_remediation_r14.py" is qualified for
    exhaustiveness in §12 E-1 (commit also adds handoff/evidence artifacts); judge acceptability.
  - §5.4 item 4 carries the full verbatim cycle-log parenthetical — check fidelity (em-dashes
    byte-verified) and whether the inline withdrawal sentence is wanted or over-explains.
  - §8.3 Kaggle row combines "50 records" (manifest result line) with "zero content-hash
    overlap" (288 vs 68 distinct-hash comparison) — confirm this pairing matches review F-3 intent.
  - Ops sync evidence reaches a second local repo (C:\Git\DatasetHarvester_Ops); if the gate
    environment lacks it, fall back to the review's §1/§4 record plus report §4.4 commands.
UNVERIFIED:
  - §12 line "quantitative sections (§1, §2, §7) reproduced exactly in the review" — carried
    from the review (zip/frozen-DB hashes and 30-entry SHA256SUMS recompute NOT re-run here;
    §2 battery was re-run by me and matches)
VERDICT: DONE
=== END RETURN ===
```


---

## 4. Mandatory battery

```powershell
python -m pytest tests -q
python -m pyflakes gemma_dataset_harvester.py tests qa_qc/probe_findings.py
python qa_qc/probe_findings.py --expect-fixed
python qa_qc/probe_findings.py            # per-line judgement only; exit code is not a gate
git status --porcelain
git diff --numstat 4917f48
```

Expected: **990 passed, 1 skipped**; pyflakes exit 0; sentinel 0/13 exit 0;
default probes 0/13 exit 1; scope = the two declared documents (+ the untracked
coder report and your own new evidence files). The `handoffs/ERRATUM-1_*` files
in the diff vs `4917f48` are the architect's issue commits, not coder work.

Additional checks:

1. **Byte-identity** of every tracked file not in the expected change set.
2. **EOL audit**: CR = 0 in both modified documents (byte scan).
3. **Coverage**: N/A (docs-only).
4. **Falsification**: N/A in the worktree sense (no tests added/changed). The
   docs-only analogue is mandatory instead: every corrected claim re-verified
   against primary sources (§5), and the battery re-run proving corpus
   neutrality.

**Architect-observed results at dispatch (for comparison, not for trust):**
scope CLEAN (2 docs: +60/−8 and +2/0; 1 untracked report); battery re-run by the
architect: 990 passed / 1 skipped (114.59 s), pyflakes exit 0, sentinel 0/13
exit 0; CR = 0 in all three files; `git show --numstat 41043e0 -- tests/` =
78/31 for `tests/test_remediation_r14.py` only; `git grep -i officer` at
`4917f48` matches only the handoff's own claim line, the architect review, and
the review's cycle-log record; ops repo 0 ahead / 0 behind `origin/master`;
`live/LIVE_RUN_NOTES.md` lines 389 and 450 confirm the 50-record result and the
288-vs-68 zero-overlap comparison.

---

## 5. Firsthand requirements (do not trust the coder)

For each item: run the command, read the cited text, quote the output.

1. **A1/E-1 (load-bearing):** `git show --numstat 41043e0` — confirm exactly one
   pre-existing test file changed (`tests/test_remediation_r14.py`, +78/−31) and
   that every other path is a handoff/evidence artifact. `git show ef1dfbc --
   tests/test_kaggle_source.py` — confirm the AST rewrite of
   `test_module_has_no_kaggle_import_text` is in KAGGLE-2, and the commit message
   says "(AST import-contract rewrite, D2)". Confirm the test existed pre-rewrite
   (`git grep -n test_module_has_no_kaggle_import_text ef1dfbc~1 -- tests/`).
   **Known report nit to rule on:** the coder report §4.1 breaks the 28 non-test
   paths down as "(2 handoffs, 5 reports, 18 logs, cycle_log +12)"; the architect's
   count is 2 handoffs, 6 reports, 19 logs, + cycle_log. Decide whether this
   parenthetical miscount is a report-accuracy FAIL or a non-blocking observation
   (the substantive claim — one test file, all else additive evidence — is true).
2. **A2/E-2:** `git grep -n -i officer 4917f48` and on the working tree — confirm
   no live assertion of the typo event remains (only quoting/refuting contexts).
   Confirm the parenthetical quoted in §5.4 item 4 matches the cycle-log KAGGLE-3
   Evidence line **byte-for-byte** (em-dashes U+2014 included).
3. **A3/E-3:** read the corrected §8.3 Kaggle row; verify the survey citation
   (cycle-log DESIGN RECORD 2026-12-07, "Live survey finding") and the smoke
   citation (`live/LIVE_RUN_NOTES.md` 2026-12-08 section: 50 records; 288 vs 68
   distinct hashes, 0 shared; commit `53ca89b`). Search for any recorded owner
   ruling on Kaggle's value (cycle log, plans, live notes) — the row claims none
   exists; confirm.
4. **A4/E-4:** `git -C C:\Git\DatasetHarvester_Ops rev-list --count
   origin/master..master` and the reverse — both 0. (The ops repo exists in this
   environment; if unreachable, say NOT RUN with reason and fall back to the
   architect review's 2026-12-10 record.)
5. **A5/E-5:** read `C:\Git\Corpus Architect\docs\CONTRACT.md` §3 (division-of-
   judgement table) and §9c (option 2). Confirm the inserted note is attributed,
   dated, labeled an assessment and NOT an owner decision, and names the
   sandboxing requirement.
6. **A6/E-6:** `qa_qc/reports/OUTSTANDING_ITEMS_2026-12-05.md` §3 — confirm 508
   rows (500 biology, 8 python), empty canonical key, all in train, and the
   check-at-next-generation instruction.
7. **A7:** §12 errata table maps E-1…E-7 to F-1…F-4 and cites the architect review
   as authority; the top pointer sits after the header block and before §0;
   `git show 1ba06fe:docs/PROJECT_STATE_HANDOFF_2026-12-10.md` still contains the
   original (uncorrected) text — history was not rewritten.
8. **A8:** root document diff vs `4917f48` is exactly +2/0 (banner + blank line),
   inserted between the title and the December 5 paragraph; no other line changed.
9. **A9/A10:** scope, byte-identity, CR=0, and the full battery yourself.
10. **Truthfulness sweep (task-scoped):** read the ENTIRE diff of both documents.
    Every new or altered sentence must be true against the repo; assessments must
    be labeled as assessments; no new unsourced claim and no new owner decision
    may appear. A false canonical sentence is a FAIL.

**Architect adjudications already made (do not re-litigate, but flag if you
disagree with evidence):** (a) the A1-mandated "touched only
tests/test_remediation_r14.py" wording is qualified by §12 E-1's exhaustive
numstat — ACCEPTED (the handoff wording was over-broad, an issuer defect of the
same class as HANDOFF-1's fence); (b) the full verbatim cycle-log parenthetical
in §5.4 item 4 — ACCEPTED; (c) §9 "Recommended audit focus" intentionally
unchanged — correct, out of scope; (d) the architect review's own "+109/−31"
figure is wrong (combined stat bar); the coder's +78/−31 numstat figure governs,
and the correction will be recorded in the cycle log, not by rewriting the review.

---

## 6. Verdict rules

**FAIL** if any of:

- a battery item fails;
- an acceptance criterion A1–A11 is unmet;
- a previously-INFO probe flips to BUG-CONFIRMED;
- existing tests were weakened/deleted/skipped;
- scope drift beyond the expected file set;
- a canonical doc sentence is false, or an assessment is presented as a record
  or an owner decision;
- EOL discipline is broken;
- the coder's report overclaims something the output does not show (rule on the
  §4.1 parenthetical miscount per §5 item 1).

**PASS** only when all of the above are clean.

---

## 7. Return contract

Write the evidence file `qa_qc/reports/ERRATUM-1_iter1_qa.md` using the skeleton
in `handoffs/README.md` §7.6, then append this block to it **and** paste the same
block in your chat reply:

```
=== HANDOFF RETURN ===
TASK: ERRATUM-1 — docs errata F-1..F-4 + superseded banner
ROLE: QAQC
ITERATION: 1
MODE: A (repo access)
BASE_COMMIT: 4917f48
HEAD_AT_RETURN: <git rev-parse --short HEAD>
TREE_AT_RETURN: <n> modified, <n> untracked
REPORT_PATH: qa_qc/reports/ERRATUM-1_iter1_qa.md
BATTERY:
  pytest:           PASS <n> passed, <n> skipped | FAIL <n> failed (<test ids>)
  pyflakes:         PASS exit 0 | FAIL <n> findings (<files>)
  probes-default:   <n>/13 confirmed, exit <n>
  probes-sentinel:  PASS exit 0 | FAIL <n> confirmed
  scope:            CLEAN | DRIFT <paths>
  byte-identity:    CLEAN | VIOLATION <paths>
  eol:              CLEAN | VIOLATION <paths>
  coverage:         N/A (docs-only)
CRITERIA:
  A1 .. A11         MET | UNMET — <one-line evidence each>
FIRSTHAND:
  - <item 1..10>    PASS | FAIL | NOT RUN — <one-line result>
DISPOSITIONS:
  - report §4.1 parenthetical miscount   ACCEPT-AS-OBSERVATION | REQUIRE-CHANGE — <ruling + why>
FLAGS_FOR_AUDITOR:
  - <judgment call, explicitly not a failure>
UNVERIFIED:
  - <claim> — ASSERTED (not executed)
VERDICT: PASS | FAIL
=== END RETURN ===
```

Rules: report observed values, not expected ones; `NOT RUN` needs a one-line
reason; every criterion line carries real evidence; `FAIL` requires at least one
numbered `FAILURES` entry with an acceptance-testable required change. Do not
omit the block — a return without it, or one that disagrees with the file, is
sent back before any bookkeeping.
