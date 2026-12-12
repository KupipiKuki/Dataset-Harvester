# Coder Handoff — `LEVER-GUARD-1` (iteration 1)

> **Execution mode:** MODE_A_REPO_ACCESS
> **Issued:** 2026-12-12 by the Architect (session model, alibaba-token-plan/qwen4-max)
> **Repo:** `C:\Git\Dataset Harvester`
> **Base commit (HEAD):** `95430cf`
> **Working tree at issue:** CLEAN
> **Baseline at issue:** 1111 passed / 1 skipped (EXEC-1B-REFINE gate)
> **Authority:** TOMB-1 auditor finding 2 (carried liability, cycle log):
> the recovery-lever family silently composes/drops conflicting combinations.
> Owner direction 2026-12-12: proceed. FLAG-1/2/3 micro-fixes folded in (Part B).

---

## 1. Your role

You are the **CODER**. Implement exactly **one** task in two parts: (A) the
one-action lever guard, (B) the carried FLAG-1/2/3 micro-fixes. You do not
verify your own work — an independent QAQC pass follows.

Rules: scope discipline; no drive-by refactors; do not weaken/delete/skip
existing tests EXCEPT the §4 forced pins and the ONE adjudicated behavioral
update (L5); no new dependencies; no commits; UTF-8/LF (CR = 0); never write to
the checkout's `harvested_datasets/` or `harvester_state.db`; crafted fixtures
only; no orphan processes/temp dirs.

---

## 2. Objective

**The defect class (measured, TOMB-1 auditor + reconnaissance):** `run()`'s
action branches RETURN or fall through, so a second action lever is silently
dropped (`--open-request X --defer-source org/x` → rc 0, defer dropped) or
silently composed (`--open-request X --clear-request Y` → both fire in the
recovery block). Harvest knobs (`--workers/--timeout/--no-schema-cache/
--kaggle-config/--discovery-config`) and dead scoping modifiers are silently
ignored with action levers. Several help texts already SAY "combine with
nothing else" — prose only, nothing enforces it.

**Acceptance criteria (verbatim — every one needs named evidence):**

> **L1 (one action).** Define the ACTION lever set: `--revise`, `--recover`,
> `--clear-schema-cache`, `--list-deadletters`, `--open-request`,
> `--clear-request`, `--list-requests`, `--unlock`, `--export-check`,
> `--decide-license`, `--decide-split-role`, `--retire-source`,
> `--defer-source`, and `--duplicate-report` in its BARE audit shape
> (`args.duplicate_report is True`). When `--duplicate-report` carries a PATH
> (str) it is an INPUT modifier for `--defer-source`, NOT an action (the
> existing pre-work PATH guards stay unchanged). TWO OR MORE actions in one
> invocation → loud refusal in the PRE-WORK window (before config read, lock,
> or any DB file): a bounded single-line ValueError naming the conflicting
> flags, exit 1, NOTHING executed (no DB/lock file created — test-pinned).
>
> **L2 (harvest knobs are harvest-only).** `--workers`, `--timeout`,
> `--no-schema-cache`, `--kaggle-config`, `--discovery-config` with ANY action
> lever → loud pre-work refusal naming the knob and the action. (The existing
> loud `--revise` + kaggle/discovery refusals are subsumed — keep their
> "harvest-mode flag" message match or update the two tests minimally if the
> message changes; prefer preserving the existing message substring.) Harvest
> mode (no action) keeps all knobs working.
>
> **L3 (dead modifiers refuse).** A scoping/input modifier that its action
> does not consume → loud pre-work refusal. At minimum: `--dataset` without
> `--clear-schema-cache`; `--retire-note`/`--retired-by` without
> `--retire-source`; `--defer-note`/`--deferred-by` without `--defer-source`;
> `--decision`/`--decision-sha`/`--decision-note`/`--decided-by` without
> `--decide-license` or `--decide-split-role`; `--decision-split` without
> `--decide-split-role`. `--category`: allowed ONLY with actions whose helpers
> actually consume it — READ the helper signatures (`_run_export_check`,
> `_run_list_deadletters`, the recovery block, `_run_defer_source`,
> `_run_retire_source`, `_run_duplicate_report`, revise) and enumerate the
> consumption map in your report; refuse `--category` with non-consuming
> actions. The tested preserve-list (L4) governs: every combination below
> must keep working.
>
> **L4 (PRESERVE list — all must stay green).** recover+category;
> clear-schema-cache+dataset(+category); defer-source+category+defer-note+
> deferred-by(+duplicate-report PATH); defer-source sweep WITHOUT category;
> retire-source+category+retire-note+retired-by; duplicate-report(bare)+
> category(+duplicate-threshold); revise+category; workers/timeout/
> no-schema-cache/kaggle-config/discovery-config+category with HARVEST;
> decide-license+decision/decided-by/decision-note(/decision-sha);
> decide-split-role+decision-split/decision/...; the existing loud refusals
> (revise+kaggle/discovery, duplicate-report PATH alone, defer+bare
> duplicate-report, missing required retire/defer inputs, malformed request
> ids, workers<1, timeout<=0, duplicate_threshold out of range).
>
> **L5 (the ONE adjudicated behavioral update).**
> `tests/test_duplicate_report.py:548-554` currently PINS the silent drop
> (`--revise --duplicate-report` → audit runs alone, exit 0, no manifest).
> That pinned drop IS the defect class. Under L1 the combination must REFUSE
> loudly. Update that test's expectation to the refusal (exit 1 / ValueError,
> no audit written), with a documented-deviation comment (R-12 mandated-
> adaptation precedent). This is the ONLY existing behavioral expectation
> that changes; it is architect-adjudicated, not a weakening. No other test's
> assertions change.
>
> **L6 (dual shape preserved).** `--duplicate-report` bare = audit action;
> PATH = defer input. The existing pre-work guards (PATH-without-defer raises;
> defer+bare raises) stay byte-identical in behavior.
>
> **L7 (Part B — FLAG-1/2/3 micro-fixes).** (a) FLAG-1: wrap the
> `ast.literal_eval` in `_io_exec_parse_pairs` (module ~3501) in the SAME local
> `warnings.catch_warnings()` + `simplefilter("ignore", SyntaxWarning)` idiom
> as the three REFINE sites; extend the zero-leak tests to reach
> `_io_exec_parse_pairs` AND the `_freshness_io_exec`/run_record path with an
> invalid-escape io_pairs element (zero SyntaxWarnings, verdict unchanged).
> The module header claim (~939-941, "the static ast.parse/ast.literal_eval
> calls suppress their SyntaxWarning locally") becomes TRUE for every static
> site. (b) FLAG-2: tighten the test comment (~1082-1085) to name the scope
> (the suppression sites; R1's allowlist change alters 4 gate reasons — not
> the suppression). (c) FLAG-3: the "compile the text" comment (~2931-2936) →
> precise wording (ast.parse builds the tree; CPython 3.14 warns while folding
> the constant; literal_eval compiles in eval mode). Observable claims stay
> true.
>
> **L8 (docs truthful).** README run-notes section: a short one-action-rule
> note (one action lever per invocation; conflicting combinations and
> harvest-knob misuse refuse loudly before any work; scoping modifiers allowed
> per the consumption map). Help/docstrings: the "combine with nothing else"
> prose is now ENFORCED — state the guard truthfully where the levers are
> documented. No other README change.
>
> **L9.** `HARVESTER_VERSION` → `"0.9.0-guard1"`. Forced pins per §4 — minimal
> literal/prose substitutions, every one listed, INCLUDING the standing PROSE
> sweep (`marker|build|pins here` + version-token sweep), not just literals.
>
> **L10.** Battery: full suite green — 1111 prior tests unweakened (only the
> L5 adjudicated update + §4 forced pins differ) plus the new guard/micro-fix
> tests (exact counts); pyflakes 0 on module+tests+probe; sentinel 0/13 exit 0;
> default probes 0/13 exit 1 (not a gate); `--help` exit 0; tree_audit
> scope/byte-identity/EOL PASS; CR = 0; no orphans/temp dirs. Falsification:
> the new tests fail at the base `95430cf` for the right reasons (worktree,
> never git stash, removed after).

---

## 3. Binding context

- Reconnaissance (architect-audited): run() spans ~12389-13213; the pre-work
  ValueError window ~12772-12799 (workers/timeout/duplicate_threshold/
  PATH-without-defer/request-id guards) is where the guard belongs — BEFORE
  config load (~12813), lock, DB. Action branches: unlock ~12828 (returns),
  list-requests ~12853 (returns, lock-free by design), recovery block
  ~12862-12930 (co-fires its five levers, returns), decide-license ~12933,
  decide-split-role ~12935, retire ~12940, defer ~12946, export-check ~12948,
  duplicate-report ~12953 (each returns). Harvest knobs consumed only at
  ~12978-12979 / ~13036; kaggle/discovery at ~13006-13026.
- The guard is a PRE-WORK validation, not a new execution path: it raises
  ValueError in the established window (exit 1, traceback surfacing is the
  module's convention). It must not take the lock or create any file.
- `--list-requests` stays lock-free (TOMB-1 T5, pinned); the guard does not
  change that — it only refuses conflicting companions.
- The recovery block's internal co-firing becomes unreachable for multi-action
  combos (the guard refuses first); do NOT restructure the block's internals
  beyond what the guard requires (minimal diff).
- FLAG-1 site: `_io_exec_parse_pairs` ~3475-3509, literal_eval at ~3501,
  reached via `_io_exec_run_record` ~3539. The three REFINE suppression sites
  (~2938/2957/3418) are the idiom to copy. Zero-leak tests at
  tests/test_exec1b_io_exec.py ~1078-1146 (extend, don't weaken).
- Version pins: grep `0.9.0-exec1b1` across tests/ + the prose sweep. The
  standing rule (EXEC-1B-REFINE process finding): travelling present-tense
  prose moves with its pin; history prose stays.

---

## 4. Expected file set / forced-pin carve-out

- Modified: `gemma_dataset_harvester.py` (the guard in the pre-work window +
  action-set definition + consumption map; FLAG-1 suppression site; FLAG-3
  comment; version bump + comment; help/docstring truthfulness),
  `README.md` (one-action note ONLY),
  `tests/test_duplicate_report.py` (the L5 adjudicated update + any forced
  version pin), `tests/test_exec1b_io_exec.py` (L7 zero-leak extension +
  FLAG-2 comment + forced version pins).
- New: `tests/test_lever_guard.py` (the refusal matrix + preserve-list +
  nothing-executed proofs + consumption-map pins),
  `qa_qc/reports/LEVER-GUARD-1_iter1_coder.md`.
- Forced-pin files (version literals + travelling prose ONLY): the grep set
  (r6, r16, duplicate_report, defer_source, exclusion_durability,
  request_tombstone, exec1a census, exec1b — enumerate every one).
- Fenced byte-identical: probes, categories.yaml, configs/, cycle log,
  .github/, pyproject.toml, requirements.txt, live/ configs, the CA repo, all
  other tests beyond the forced pins + the L5 update.

---

## 5. Mandatory battery (run before reporting)

```powershell
python -m pytest tests -q
python -m pyflakes gemma_dataset_harvester.py tests qa_qc/probe_findings.py
python qa_qc/probe_findings.py --expect-fixed
python qa_qc/probe_findings.py            # per-line judgement only; exit code is not a gate
python gemma_dataset_harvester.py --help
python qa_qc/tree_audit.py --expect "<declared modified>" --allow-untracked "<new test, report>"
git status --porcelain
git diff --stat 95430cf
```

Plus: falsification worktree at `95430cf`; CR byte scan; orphan/temp check;
the TOMB-1 auditor's three probe combinations now refuse loudly with nothing
written (`--open-request X --defer-source org/x`, `--open-request X
--clear-request Y`, `--list-requests --workers 1`) — quote the refusals.

---

## 6. Return contract

Leave the tree dirty. Write `qa_qc/reports/LEVER-GUARD-1_iter1_coder.md`; end
it and your chat reply with the identical block:

```
=== HANDOFF RETURN ===
TASK: LEVER-GUARD-1 — one-action lever guard + FLAG-1/2/3 micro-fixes
ROLE: CODER
ITERATION: 1
MODE: A (repo access)
BASE_COMMIT: 95430cf
HEAD_AT_RETURN: <git rev-parse --short HEAD>
TREE_AT_RETURN: <n> modified, <n> untracked
REPORT_PATH: qa_qc/reports/LEVER-GUARD-1_iter1_coder.md
BATTERY:
  pytest:           PASS <n> passed, <n> skipped | FAIL <n> failed (<test ids>)
  pyflakes:         PASS exit 0 | FAIL
  probes-default:   <n>/13 confirmed, exit <n>
  probes-sentinel:  PASS exit 0 | FAIL
  help:             PASS exit 0 | FAIL
  scope:            CLEAN | DRIFT <paths>
  byte-identity:    CLEAN | VIOLATION <paths>
  eol:              CLEAN | VIOLATION <paths>
CRITERIA:
  L1 .. L10         MET | UNMET — <one-line evidence each>
FILES_CHANGED:
  - <path> — <what changed>
FORCED_PINS:
  - <file:line> — <old> -> <new>   (every one, prose sweep included)
CONSUMPTION_MAP:
  - <action> — consumes: <modifiers>; refuses: <modifiers>   (each action)
TESTS_ADDED: <n>
APPROACH:
  <3-6 sentences>
DEVIATIONS: NONE | <one line each — the L5 update is adjudicated, list it>
RISKS_FOR_AUDITOR:
  - <what to scrutinise>
UNVERIFIED:
  - <claim> — ASSERTED (not executed)
VERDICT: DONE | BLOCKED | NEEDS-DECISION
=== END RETURN ===
```

Observed values only; NOT RUN needs a reason.

---

## 7. Definition of done

- L1–L10 met with named evidence; the silent-compose/drop class is refused
  loudly before any work; the preserve list intact; the one adjudicated
  behavioral update documented; FLAG-1/2/3 closed; docs truthful.
- Battery green apart from the new tests, forced pins, and the L5 update;
  falsification proven; CR = 0; no orphans.
