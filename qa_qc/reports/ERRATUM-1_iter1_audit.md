# ERRATUM-1 iteration 1 — AUDITOR report

## 1. Header

- **Task:** ERRATUM-1 — docs errata F-1..F-4 of the independent architect review
  applied to `docs/PROJECT_STATE_HANDOFF_2026-12-10.md`, plus a superseded banner
  on the root `PROJECT_STATE_HANDOFF.md`.
- **Role:** AUDITOR · **Mode:** A (repo access) · **Date:** 2026-12-11
- **Base commit:** `4917f48` · **HEAD at return:** `a503829`
- **Tree at return:** 2 modified (`PROJECT_STATE_HANDOFF.md`,
  `docs/PROJECT_STATE_HANDOFF_2026-12-10.md`), 6 untracked (coder report, QAQC
  report, 3 QAQC evidence scripts, and this audit report).
- **Inputs read in full:** `handoffs/ERRATUM-1_auditor_handoff.md`,
  `handoffs/ERRATUM-1_coder_handoff.md` (A1–A11), the architect review
  `qa_qc/reports/HANDOFF-2026-12-10_architect_review.md` (F-1…F-4),
  `qa_qc/reports/ERRATUM-1_iter1_coder.md`,
  `qa_qc/reports/ERRATUM-1_iter1_qa.md`, `handoffs/README.md` §7.6.
- **Fences:** read-only. I modified nothing; wrote only this report. No commits,
  no stash. My one transient helper script
  (`qa_qc/reports/ERRATUM-1_iter1_audit_checks.py`) was deleted after use; the
  checks are reproduced as inline one-liners in §2/§4.

---

## 2. Commands run + trimmed output

```
git rev-parse --short HEAD                              → a503829
git status --porcelain                                  → M PROJECT_STATE_HANDOFF.md
                                                            M docs/PROJECT_STATE_HANDOFF_2026-12-10.md
                                                            ?? (coder report, qa report, 3 qa scan scripts)
git diff --numstat 4917f48                              → 2  0  PROJECT_STATE_HANDOFF.md
                                                            60 8  docs/PROJECT_STATE_HANDOFF_2026-12-10.md
                                                            158 0 handoffs/ERRATUM-1_auditor_handoff.md
                                                            221 0 handoffs/ERRATUM-1_coder_handoff.md
                                                            589 0 handoffs/ERRATUM-1_qaqc_handoff.md
git diff --name-only 4917f48 -- <src|tests|probe|cycle_log|review>  → (empty; all byte-identical)

# F-1 (load-bearing):
git show --numstat --format="" 41043e0 -- tests/        → 78 31 tests/test_remediation_r14.py   (only test path)
git show --stat --format="" 41043e0 -- tests/test_remediation_r14.py
                                                        → "109 ++++...----" bar; summary "78 insertions(+), 31 deletions(-)"
git log -1 --format=%B ef1dfbc                          → "...(AST import-contract rewrite, D2)... Auditor APPROVE, D1/D2 ratified."

# F-2:
git grep -n -i officer 4917f48                          → 3 files: doc:183 (claim), cycle_log.md:599 (review record),
                                                            review:55/56/134
git log --all --grep officer                            → (empty)
# doc quote vs cycle_log.md:538 inner text, whitespace-normalised → MATCH (U+2014 x2 both sides)
# D2 doc quote vs cycle_log.md:524 bold phrase, core-normalised → MATCH

# F-3:
qa_qc/cycle_log.md:546                                  → "Kaggle does not carry prose/SE/PM/documentation corpora..."
live/LIVE_RUN_NOTES.md:389                              → "50 records (45 train / 5 eval), 18 quarantined"
live/LIVE_RUN_NOTES.md:450-451                          → "HF smoke (288 distinct content hashes) and the Kaggle harvest (68) share **0** hashes"
git show --numstat --format=%s 53ca89b -- live/LIVE_RUN_NOTES.md → 78 1 "live: add the Kaggle pinned-read smoke..."

# F-4.3(a) biology:
qa_qc/reports/OUTSTANDING_ITEMS_2026-12-05.md:43-48     → "...508 rows with that key, all in `train` (500 biology and 8 Python)..."

# F-4.4 CONTRACT anchors:
C:\Git\Corpus Architect\docs\CONTRACT.md:50             → "## 3. Division of judgement"
C:\Git\Corpus Architect\docs\CONTRACT.md:233            → "### 9c. Criteria and the test-suite gap (2026-12-10)"
C:\Git\Corpus Architect\docs\CONTRACT.md:265            → "Make test execution a real verifier - execute `unit_tests`..."

# Recoverability / no rewrite:
git show 1ba06fe:docs/PROJECT_STATE_HANDOFF_2026-12-10.md → retains all 4 original passages
git log --oneline -- docs/PROJECT_STATE_HANDOFF_2026-12-10.md → only 1ba06fe

# Architect review NOT rewritten:
qa_qc/reports/HANDOFF-2026-12-10_architect_review.md:43 → still "(+109/-31)"   (correct: --stat bar width)

# Banner staleness:
root:16  → "`gemma_dataset_harvester.py`, 6,440 lines, ... `SCHEMA_VERSION = 6`"
root:17  → "**677 passed, 1 skipped** ..."
python -c "..."  → gemma_dataset_harvester.py: 588893 bytes, 12092 LF; SCHEMA_VERSION = 10
pytest → 990 passed, 1 skipped

# EOL (bytes):
docs/PROJECT_STATE_HANDOFF_2026-12-10.md → 20523 B, CR 0, LF 359
PROJECT_STATE_HANDOFF.md                 → 49022 B, CR 0, LF 704

# Battery:
python -m pytest tests -q                → "990 passed, 1 skipped in 114.18s"  exit 0
python -m pyflakes gemma_dataset_harvester.py tests qa_qc/probe_findings.py → (no output) exit 0
python qa_qc/probe_findings.py --expect-fixed → "SENTINEL: all probes fixed (0 confirmed) - exit 0"  exit 0
```

---

## 3. Per-criterion table

| # | Verdict | Evidence (observed) |
|---|---|---|
| A1 | **MET** | §5.4 item 1 re-attributed to "**KAGGLE-2 (deviation D2, commit `ef1dfbc`)**"; states R14-FLAKE-1 (`41043e0`) "touched only `tests/test_remediation_r14.py`". `git show --numstat 41043e0 -- tests/` → 78/31, exactly one test file; ef1dfbc message carries "(AST import-contract rewrite, D2)" + "D1/D2 ratified"; cycle_log.md:524 D2 quote byte-faithful (normalised match). Justification preserved. |
| A2 | **MET** | The "officer audit" event is withdrawn; the documented inline-auditor fact is kept with the cycle_log.md:538 parenthetical quoted verbatim (whitespace-normalised match True, U+2014 ×2 both sides). `git grep -i officer 4917f48` → only doc:183 (claim), cycle_log:599 (review record, a refuting document), review:55/56/134. No live assertion remains; surviving doc occurrences (doc:197, doc:352) are withdrawal/refutation text. |
| A3 | **MET** | §8.3 Kaggle row reclassified: "'Low value, keep for option' is the issuing agent's assessment; no owner ruling … is recorded". Cites cycle_log.md:546 (2026-12-07 survey) and LIVE_RUN_NOTES.md:378/389/450 (smoke; commit 53ca89b). Truthful: 50 harvested ⊂ 68 measured; whole 68-set shares 0 hashes with HF's 288, so the 50-subset also has zero overlap. |
| A4 | **MET** | §8.3 ops row: local `master` `e4395d9` in sync with `origin/master` (both dates credited); residual "one git lineage, no independent backup beyond GitHub"; private/internal publication class governs further copies — matching review F-4.2 and the doc's own §7 "Publication class \| Private / internal". |
| A5 | **MET** | §8.1 gains a nested note dated 2026-12-11, labelled "the reviewing architect's position — an assessment, **not** an owner decision"; names the sandboxing requirement; cites CONTRACT.md §3 (:50) and §9c option 2 (:233/:265). Attribution is accurate: §3 assigns judgement rows to CA, §9c option 2 = "execute `unit_tests` … pass rate as the measure". |
| A6 | **MET** | New §8.3 row "Biology eval-coverage constraint": 508 rows (500 biology, 8 python), empty canonical key, all in `train`, next-generation coverage check — reproduces OUTSTANDING_ITEMS_2026-12-05.md:43-48 exactly. |
| A7 | **MET** | §12 "Errata (2026-12-11)" is the last section; table E-1…E-7 → F-1/F-2/F-3/F-4.2/F-4.4/F-4.3(a)/F-4.3(b); authority cited as the architect review; pointer at doc:10 (after header block, before §0 at doc:14); `1ba06fe` still holds all four originals; doc's only history is `1ba06fe` (no rewrite). |
| A8 | **MET** | Root diff vs 4917f48 = 2/0; banner at root:3 between title (root:1) and Dec 5 closeout (root:5); stale figures "6,440-line module, schema v6, 677 tests" match root:16/root:17 and are stale vs 12,092 lines / SCHEMA_VERSION=10 / 990 tests. No other line changed. |
| A9 | **MET** | Status = exactly the 2 declared documents modified (+ untracked evidence); `git diff --name-only 4917f48` shows only the 2 docs + 3 architect issue handoffs (0b96c47/a45645e/a503829). src/tests/probe/cycle_log/review byte-identical. CR=0 in both docs. |
| A10 | **MET** | pytest 990 passed / 1 skipped (114.18 s) exit 0; pyflakes exit 0; sentinel 0/13 exit 0. Docs are read by no test/probe; corpus neutrality confirmed. |
| A11 | **MET** | Truthfulness sweep of the whole diff (§4 below): every corrected sentence traced to a primary source; two assessments explicitly labelled (Kaggle issuer assessment; architect position "not an owner decision"); no new owner decision; the 8 deletions are exactly the 4 replaced passages, so "No other statement in this document was altered" is true. |

---

## 4. Firsthand checks

### 4.1 — F-1 attribution (A1/E-1), the load-bearing correction — PASS
`git show --numstat 41043e0 -- tests/` → `78 31 tests/test_remediation_r14.py`
(one and only test path); the remaining 28 paths are new files with 0 deletions.
The rewritten test is in `ef1dfbc` (commit message: "(AST import-contract
rewrite, D2)", "D1/D2 ratified"). Cycle-log anchors byte-faithful
(cycle_log.md:497 R14 "Files … only (+78/-31)"; :524 D2 phrase matched
normalised). **Adjudication (d) re-checked and sound:** `git show --stat` of
`41043e0` renders a `109`-wide bar because it is 78 insertions + 31 deletions on
one line; the summary line itself reads "78 insertions(+), 31 deletions(-)". The
review's "+109/−31" is that bar width; the doc uses +78/−31, matching the cycle
log. The architect review is correctly left unrewritten.

### 4.2 — F-2 officer claim (A2/E-2) — PASS
Base grep → 3 files, all stating or refuting the claim; `git log --all --grep
officer` empty. The doc:197 withdrawal sentence says the string "appears in no
KAGGLE-3 report, log, or cycle-log line" — the only cycle-log hit (599) is the
review-record entry (a refuting document, not a KAGGLE-3 line), so the carve-out
"outside the documents that state or refute it" is accurate. The retained
parenthetical is byte-faithful to cycle_log.md:538.

### 4.3 — F-3 Kaggle value (A3/E-3) — PASS with a precision note (see §7 obs.)
Survey (cycle_log.md:540/:546) and smoke (LIVE_RUN_NOTES.md:378/:389/:450;
commit `53ca89b` = "live: add the Kaggle pinned-read smoke …", +78/−1) both
verified. "50 records with zero content-hash overlap" is true: the zero-overlap
measurement is over the 68-record harvest (= 50 harvested + 18 quarantined), and
the 50 are a subset, so the 50 also share 0. No owner ruling exists anywhere
searched; the row states its absence, not an owner stance. The pairing of the
manifest count (50) with the overlap denominator (68) is the one A3 and review
F-3 mandate — recorded as a non-blocking precision observation, not an error.

### 4.4 — Ops sync (A4/E-4) — PASS
The corrected row credits the review's 2026-12-10 verification and a 2026-12-11
re-check (0 ahead / 0 behind on `e4395d9`, confirmed in the QAQC report and
consistent with the review's §1 "Ops state" row). The residual risk statement
matches F-4.2 exactly (one git lineage, no independent backup beyond GitHub;
private/internal publication class). I did not re-enter the ops repo myself
(out of the changed sentences; record stands on two independent role checks) —
see UNVERIFIED.

### 4.5 — Biology constraint (A6/E-6) and CONTRACT anchors (A5/E-5) — PASS
OUTSTANDING_ITEMS_2026-12-05.md:43-48 reproduces 508 / 500 biology / 8 Python,
empty canonical key, all in `train`, and the next-generation coverage
instruction — the doc row matches. CONTRACT.md:50 (§3 division of judgement) and
:233/:265 (§9c option 2 "execute `unit_tests` … pass rate as the measure") read
in full; the note's attribution is accurate and it is dated and explicitly
labelled "**not** an owner decision".

### 4.6 — Coherence with the "add, don't edit" convention (dimension 3) — PASS
The architect review (historical evidence) is untouched and still says
"+109/−31"; the +78/−31 correction lives only in the canonical document
(§5.4 item 1, §12 E-1) and is queued for the cycle-log record at bookkeeping.
That is the correct handling: rewriting the review would violate "historical
evidence under `qa_qc/reports/` is never rewritten," and the canonical doc — the
document whose fitness is the task — carries the truth. The original handoff
text is recoverable at `1ba06fe`; no history rewrite (`git log` on the doc shows
only `1ba06fe`).

### 4.7 — Root banner vs Dec 5 closeout (dimension 4) — PASS
The banner marks the doc historical and points forward with the errata. It quotes
only the November-29 snapshot figures (root:16/17), which are genuinely stale;
the still-valid Dec 5 closeout paragraph (root:5, the publication record) is
neither edited nor contradicted — it itself already says "The snapshot and
roadmap below are the historical November 29 record." No overclaim: the banner's
final clause "no other line of this document was changed" is literally true
(2/0). A fresh reader is pointed to the current record. Non-blocking readability
note in §7.

---

## 5. Scope / byte-identity / EOL / coverage

- **Scope:** CLEAN — `git status --porcelain` = the 2 declared documents; the
  only other diff paths vs `4917f48` are the architect's issue handoffs
  (`0b96c47`, `a45645e`, `a503829`) — workflow, not coder work.
- **Byte-identity:** CLEAN — src/tests/probe/cycle_log/architect-review
  (`git diff --numstat 4917f48 -- <those>`) empty. Tree audit (QAQC) PASS over
  707 tracked files.
- **EOL:** CLEAN — docs/… 20523 B, CR 0, LF 359; root 49022 B, CR 0, LF 704.
- **Coverage:** N/A (docs-only; no statement/executable change).
- **Corpus neutrality:** the two documents are read by no test or probe; battery
  reproduces 990/1, pyflakes 0, sentinel 0/13.

---

## 6. Falsification results (docs-only analogue)

Attempted to break each corrected claim and it survived:
1. **F-1 survived** the falsification attempt — one and only one pre-existing
   test file in `41043e0`; the rewrite is in `ef1dfbc`, not R14. Adjudication (d)
   re-derived from `--stat` vs `--numstat` renderings independently.
2. **F-2 withdrawal is complete** — no live assertion; the surviving strings are
   the withdrawal sentence, the E-2 row, and the refuting review/record.
3. **F-3 has no invented owner decision** — searched cycle log, live notes,
   plans/ops; the only "low value" is the document's own quoted assessment, now
   labelled as the issuer's.
4. **Quote fidelity** — both retained quotes (D2 phrase; KAGGLE-3 parenthetical)
   normalise-equal to the cycle log; em-dashes present on both sides.
5. **Battery** — reproduced exactly on the final tree.

---

## 7. Findings (auditor)

**[material]** — none. No false canonical sentence, no assessment presented as a
record or owner decision, no rewritten history, no scope drift, no overclaim.

**[observation]** items (non-blocking; owner in parentheses):
1. **[observation]** `docs/PROJECT_STATE_HANDOFF_2026-12-10.md:288` — the Kaggle
   row pairs "50 records" (manifest result, LIVE_RUN_NOTES.md:389) with "zero
   content-hash overlap", which is measured over the 68-record harvest
   (LIVE_RUN_NOTES.md:450). True (50 ⊂ 68), and it is the exact A3 / review F-3
   pairing; an optional "(over the 68-record harvest; the 50 harvested are a
   subset)" would remove all ambiguity. (owner: architect / future task)
2. **[observation]** `docs/PROJECT_STATE_HANDOFF_2026-12-10.md:183-184` — the
   A1-mandated "touched only `tests/test_remediation_r14.py`" is read literally
   over-broad (the commit also adds 28 new evidence artifacts); §12 E-1 carries
   the exhaustive numstat. Adjudicated (a), concurred; an optional one-line
   inline qualifier would make §5.4 item 1 self-contained. (owner: architect)
3. **[observation]** `docs/PROJECT_STATE_HANDOFF_2026-12-10.md:10` — the pointer
   says "F-1–F-4 … applied inline"; F-4.1 needed no change. §12 is the precise
   enumeration; not misleading. (owner: architect)
4. **[observation]** `PROJECT_STATE_HANDOFF.md:3` — the banner's "Superseded —
   historical record" sits above the still-valid Dec 5 publication-record
   paragraph; the banner quotes only Nov-29 figures so it does not itself
   contradict it, and the Dec 5 paragraph self-identifies its snapshot as the
   historical record. A reader scanning only line 3 might briefly take the whole
   doc (incl. Dec 5) as historical; adding "its December 5 closeout paragraph
   remains the publication record" would remove the ambiguity. (owner: architect)
5. **[observation]** `qa_qc/reports/ERRATUM-1_iter1_coder.md:110` — the §4.1
   parenthetical "(2 handoffs, 5 reports, 18 logs, cycle_log +12)" enumerates 26
   against its own "28 paths"; the true split is 2 handoffs / 6 reports / 19 logs
   / +cycle_log (QAQC §4.1; my `--numstat` recount agrees). Confined to the
   coder's report; affects neither task document nor any criterion. Concurs with
   the QAQC ACCEPT-AS-OBSERVATION disposition. (owner: architect — bookkeeping
   note only)

**On the architect-review handling (dimension 3):** I concur — the review stays
unrewritten with its +109/−31 bar-width figure, and the +78/−31 correction is
recorded in the cycle log at bookkeeping while the canonical doc carries the
truth. This honours "historical evidence is never rewritten."

---

## 8. Open flags for the next role

1. At bookkeeping, record in `qa_qc/cycle_log.md` the +109/−31 (review bar width)
   → +78/−31 (numstat) correction for `41043e0`, so the review's figure is
   reconciled without editing the review.
2. The four observations in §7 are optional precision tweaks; none blocks DONE.
3. Verdict APPROVE: the ERRATUM-1 task is done to audit standard; the cycle may
   mark it DONE.

---

## 9. === HANDOFF RETURN ===

```
=== HANDOFF RETURN ===
TASK: ERRATUM-1 — docs errata F-1..F-4 + superseded banner
ROLE: AUDITOR
ITERATION: 1
MODE: A (repo access)
BASE_COMMIT: 4917f48
HEAD_AT_RETURN: a503829
TREE_AT_RETURN: 2 modified, 6 untracked
REPORT_PATH: qa_qc/reports/ERRATUM-1_iter1_audit.md
BATTERY:
  pytest:           PASS 990 passed, 1 skipped
  pyflakes:         PASS exit 0
  probes-default:   NOT RE-RUN (sentinel run instead; default exit code not a gate per README §9)
  probes-sentinel:  PASS exit 0
  scope:            CLEAN
  byte-identity:    CLEAN
  eol:              CLEAN
  coverage:         N/A (docs-only)
CRITERIA:
  A1  MET — §5.4 item 1 re-attributed to KAGGLE-2 D2 (ef1dfbc); 41043e0 --numstat tests/ = 78/31 (one file); ef1dfbc msg "(AST import-contract rewrite, D2)"; D2 quote == cycle_log.md:524; +109 is --stat bar (78+31), +78/-31 is correct
  A2  MET — officer claim withdrawn; only doc:183(claim)/cycle_log:599(review record)/review:55,56,134 at base; git log --all --grep officer empty; retained parenthetical == cycle_log.md:538 (U+2014 x2)
  A3  MET — survey (cycle_log.md:546) + smoke (LIVE_RUN_NOTES.md:389/:450, 53ca89b) cited; no owner ruling exists; row labelled issuer assessment. Note: "50 records" paired with overlap measured over 68 (50 subset of 68 -> true)
  A4  MET — ops row: e4395d9 local+GitHub in sync (both dates); residual one git lineage, no independent backup beyond GitHub; private/internal class governs copies
  A5  MET — §8.1 note dated 2026-12-11, "assessment, not an owner decision", sandboxing named; CONTRACT.md §3(:50) and §9c option 2(:233/:265) verified
  A6  MET — new §8.3 row: 508 rows (500 biology, 8 python), empty canonical key, all train, next-gen coverage check; matches OUTSTANDING_ITEMS_2026-12-05.md:43-48
  A7  MET — §12 Errata (2026-12-11) last; E-1..E-7 mapped to F-1/F-2/F-3/F-4.2/F-4.4/F-4.3(a)/F-4.3(b); authority = review; pointer doc:10; 1ba06fe retains all four originals; doc history = 1ba06fe only
  A8  MET — root diff 2/0; banner root:3 between title and Dec 5 closeout; stale figures match root:16/17 vs 12092 lines/SCHEMA_VERSION=10/990 tests; no other line changed
  A9  MET — status = 2 declared docs + untracked evidence; other diff paths are architect issue commits (0b96c47/a45645e/a503829); src/tests/probe/cycle_log/review byte-identical; CR=0 both docs
  A10 MET — pytest 990 passed/1 skipped (114.18 s) exit 0; pyflakes exit 0; sentinel 0/13 exit 0
  A11 MET — whole diff swept vs primary sources; two assessments labelled; no new owner decision; 8 deletions = 4 replaced passages, so "No other statement altered" is true
FINDINGS:
  1. [observation] docs/PROJECT_STATE_HANDOFF_2026-12-10.md:288 — "50 records" paired with an overlap measured over the 68-record harvest; true (50 subset of 68) and the A3/F-3 pairing; optional denominator clarification
  2. [observation] docs/PROJECT_STATE_HANDOFF_2026-12-10.md:183-184 — A1 "touched only tests/test_remediation_r14.py" over-broad read literally; §12 E-1 qualifies it; adjudication (a) concurred; optional inline qualifier
  3. [observation] docs/PROJECT_STATE_HANDOFF_2026-12-10.md:10 — pointer "F-1-F-4 applied inline" while F-4.1 needed no change; §12 is the precise enumeration; not misleading
  4. [observation] PROJECT_STATE_HANDOFF.md:3 — "Superseded - historical record" banner sits above the still-valid Dec 5 publication-record paragraph; banner quotes only Nov-29 figures so no contradiction, but a scanning reader might over-read; optional clarifying clause
  5. [observation] qa_qc/reports/ERRATUM-1_iter1_coder.md:110 — §4.1 parenthetical enumerates 26 vs its own 28 paths (true split 2/6/19 + cycle_log); report-only, no document or criterion affected; concurs with QAQC ACCEPT-AS-OBSERVATION
REQUIRED-CHANGES:   (none — VERDICT is APPROVE)
SUGGESTIONS:
  - Add the 68-record-harvest denominator to the Kaggle overlap sentence — owner: architect / future task
  - Add a one-line inline qualifier to §5.4 item 1 ("plus new handoff/evidence artifacts") — owner: architect
  - Add "its December 5 closeout paragraph remains the publication record" to the root banner — owner: architect
  - At bookkeeping, record +109 (review --stat bar) -> +78/-31 (numstat) for 41043e0 in cycle_log.md — owner: architect
UNVERIFIED:
  - Ops repo live sync (e4395d9, 0 ahead/0 behind) — ASSERTED (not executed here): out of the changed sentences and independently checked by the review (2026-12-10) and QAQC (2026-12-11); I did not re-enter C:\Git\DatasetHarvester_Ops
  - §7 release-fingerprint values (3x zip SHA-256, frozen DB, 30-entry SHA256SUMS) — ASSERTED (not executed): recomputed by the review 2026-12-10; not re-run here (outside the erratum's changed sentences)
VERDICT: APPROVE
=== END RETURN ===
```
