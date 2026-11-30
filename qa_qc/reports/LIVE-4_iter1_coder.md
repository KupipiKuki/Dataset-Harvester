# LIVE-4 + DOC-2 — iteration 1, coder report

Date: 2026-11-29. Base commit: `5412a79`. Deliverables kept separable: LIVE-4
is one block in `harvest_category` (+ tests C1-C4), DOC-2 is one note constant
plus two manifest-writer lines (+ tests C5-C6). No commits made.

## Changes

1. `gemma_dataset_harvester.py`
   - LIVE-4: after the M-3 all-sources-failed `RuntimeError` (:4248) and before
     the staging heal (:4284), a zero-candidate branch (:4270-4282): one
     `LOG.warning` naming the category + the exact `search_query` + the
     actionable "check search_query" hint, partial `discovery_errors` appended
     to the same line when present, the line passed through
     `_sanitize_single_line(..., 800)` (R-16 discipline), and the sparse
     `summary["discovery_empty"] = True` set ONLY here. No raise, no exit-code
     change, no status/taxonomy or `discovery_errors` change; the staging heal
     and the (empty) plan loop still run exactly as before the change.
   - DOC-2: `_QUARANTINE_SEMANTICS_NOTE` (:5305-5314) next to
     `_SCAN_SEMANTICS_NOTE` / `_RECORDS_SAVED_NOTE`; emitted as
     `"quarantine_semantics"` in the revise writer (:5874) and the harvest
     writer (:5929) — both directly after their `scan_semantics` line.
   - Comment truthfulness: the R-16 (L-4) logging block (:729-736) claimed
     "Library paths ... emit NOTHING"; amended to name the sole documented
     exception (the LIVE-4 coordinator-thread warning, emitted before any pool
     exists, so the worker-side print-safety guarantee is untouched).
   - Version: `HARVESTER_VERSION = "0.9.0-live4"` (:698); module docstring
     line (:187) and the version comment block (:680-682) updated; the
     historical LIVE-1/LIVE-3 prose preserved.
2. `tests/test_remediation_live4.py` (new): 6 tests, C1-C6.
3. `tests/test_remediation_r6.py:434`, `tests/test_remediation_r16.py:1076`:
   the two sanctioned `"0.9.0-live3"` pins -> `"0.9.0-live4"` (version literals
   only).
4. `tests/test_remediation_r9.py:369-377`: **required collateral** — see
   DEVIATIONS.

## Falsification (executed)

Worktree at `5412a79` (`git worktree add "$env:TEMP\opencode\live4-falsify2" 5412a79`),
only `tests/test_remediation_live4.py` copied in, run against the unmodified
module with the base conftest. First attempt (4 tests) was superseded: the two
negative-space guards (C3/C4) passed at base, so both were strengthened with
contrast legs per the LIVE-3 D1 precedent ("strengthened with contrast
assertions so every test fails at base — meaning unchanged") and re-falsified
in a fresh worktree with the file exactly as landed:

```
FAILED tests/test_remediation_live4.py::test_zero_candidates_warn_once_and_set_flag            (assert 0 == 1 — no ZERO-candidates line, :207)
FAILED tests/test_remediation_live4.py::test_zero_candidates_partial_outage_still_warns       (KeyError: 'discovery_empty', :255)
FAILED tests/test_remediation_live4.py::test_nonempty_candidates_no_warning_no_flag           (KeyError: 'discovery_empty', contrast leg, :285)
FAILED tests/test_remediation_live4.py::test_all_sources_fail_still_raises_without_warning    (KeyError: 'discovery_empty', contrast leg)
FAILED tests/test_remediation_live4.py::test_harvest_manifest_carries_quarantine_semantics    (KeyError: 'quarantine_semantics')
FAILED tests/test_remediation_live4.py::test_revise_manifest_carries_quarantine_semantics     (KeyError: 'quarantine_semantics', :392)
6 failed in 1.29s
```

**Exact counts: 6 failed, 0 passed.** All failure modes are assertion/KeyError
failures on the missing fix (no NameError/collection noise). Worktree removed
(`git worktree remove --force` + prune; the benign admin-dir
"failed to delete '.git/worktrees/...': Permission denied" cleanup was done
manually, `git worktree list` shows only main). Never used `git stash`.

## ACCEPTANCE — LIVE-4

- **Required change**: warn when `candidates` is empty — **MET.** One
  `LOG.warning` at :4270-4281 (category + query + "check search_query";
  partial errors ride the line); placement exactly after the abort block,
  before the staging heal. Observed line shape (test C2 capture):
  `WARNING 'python': discovery returned ZERO candidates for search_query 'q' — check search_query against the Hub; the category harvests nothing this run; partial discovery failures: likes: RuntimeError: 429 Too Many Requests (simulated outage)`
- **`summary["discovery_empty"] = True`, sparse** — **MET.** Set only in the
  zero-candidate branch (:4282); C3 proves `"discovery_empty" not in res` for
  a normal run.
- **No exit-code / taxonomy / discovery_errors / raise change** — **MET.** C1
  returns normally with all-zero counters and `discovery_errors == []`; C2
  keeps `discovery_errors` listing the failed source; C4 keeps the M-3 abort
  byte-compatible ("all rank sources failed" + every source named); probes
  unchanged (0/13 both modes).

## ACCEPTANCE — DOC-2

- **`_QUARANTINE_SEMANTICS_NOTE` content** — **MET.** :5305-5314 states:
  events summed in the category summary; the materialized quarantine.jsonl is
  the work queue and compaction dedups it by `sha256(full_code)` so its line
  count can be lower; the counter is NOT queue depth; the LIVE-2 anchor
  "6,680 quarantine events ... compacted to 4,745 unique records".
- **Both manifest writers** — **MET.** `"quarantine_semantics"` in the revise
  writer (:5874) and the harvest writer (:5929); C5 (harvest manifest, real
  `run()`) and C6 (revise manifest, real `run(--revise)`) both assert
  `manifest["quarantine_semantics"] == gh._QUARANTINE_SEMANTICS_NOTE` plus the
  dedup/queue/events/"not queue depth"/anchor substrings.

## VERIFICATION (mandatory battery, observed)

| Command | Result |
|---|---|
| `python -m pytest tests -q` | **637 passed, 1 skipped** in 69.47s (631 base + 6 new) |
| `python -m pyflakes gemma_dataset_harvester.py tests qa_qc/probe_findings.py` | exit 0 |
| `python qa_qc/probe_findings.py` | 0/13 confirmed, DEFAULT_EXIT=1 (expected) |
| `python qa_qc/probe_findings.py --expect-fixed` | sentinel: all probes fixed, SENTINEL_EXIT=0 |
| `python qa_qc/tree_audit.py --expect "gemma_dataset_harvester.py,tests/test_remediation_r6.py,tests/test_remediation_r16.py" --allow-untracked ... --ignore-untracked ...` | **FAIL** scope: `tests/test_remediation_r9.py` unexpected (see DEVIATIONS) |
| same with `tests/test_remediation_r9.py` added to `--expect` | **PASS** (scope, byte-identity, eol all PASS) |

## DEVIATIONS

- **D1 (required collateral): `tests/test_remediation_r9.py:369-377`.** The
  DOC-2 key necessarily extends the manifest top-level key set, and
  `test_run_category_failure_isolated_and_manifest_incremental` pins that key
  list exactly (`["run", "categories", "datasets", "retention_policy",
  "records_saved_semantics", "scan_semantics"]`). The battery's own 637-passed
  expectation is unreachable without updating that pin. Edited following the
  adaptation precedent documented in that very test ("R-16 mandated
  adaptation ... the manifest gains the scan_semantics note key ... at its
  fixed end position"): `quarantine_semantics` appended at the new fixed end
  position, comment updated in the same style. The prompt's `--expect` list
  missed this file; the tree audit is run twice (once verbatim → FAIL naming
  r9; once with r9 added → PASS). The tree-audit fence ("version literals
  only" for r6/r16) is otherwise respected; this is the ONLY test edit outside
  the sanctioned set.
- **D2 (test-file falsifiability):** C3/C4 carry contrast legs (LIVE-3 D1
  precedent) so every test fails at base. Test meanings unchanged: C3 still
  asserts the non-empty path stays flag-free and silent; C4 still asserts the
  3-of-3 abort raises unchanged (its contrast leg pins the 2-of-3 vs 3-of-3
  branch boundary — the trending camelCase retry must fail both spellings, the
  r12 all-fail pattern).
- **D3:** the R-16 logging comment (:729-736) was amended because its "library
  paths emit NOTHING" claim became false with the LIVE-4 warning; amendment is
  factual (sole documented exception, coordinator-thread only), no behavior
  change.

## RISKS

- `discovery_empty` is a new summary key that rides `manifest["categories"]`
  verbatim; consumers diffing the category summaries will see it only on
  empty-discovery runs (by design, sparse).
- The warning line goes through `_sanitize_single_line(zero_msg, 800)`: a
  pathological config (category/query + 3 max-bound error strings) truncates
  the tail rather than emitting a multi-line record — bounded-line discipline
  wins over completeness.
- `_configure_console_logging()` is called directly by C1-C4 (the direct-
  caller surface); it mutates the module-global handler/level exactly as every
  `run()`-calling test already does, and rebinds the stream at each call, so
  no cross-test stream capture is stale in the battery run.
- Not verified live on the Hub (no network in the cycle); the zero-candidate
  warning's real-Hub wording is exercised only through the doubles.

## Files changed (one-line summary)

- `gemma_dataset_harvester.py` — LIVE-4 zero-candidate warning + sparse flag
  (:4250-4282), DOC-2 note (:5305-5314) + both manifest writers (:5874/:5929),
  logging comment truthfulness (:729-736), version -> 0.9.0-live4
  (:187, :680-682, :698).
- `tests/test_remediation_live4.py` — new, 6 tests (C1-C6), all fail at base.
- `tests/test_remediation_r6.py` — :434 version literal only.
- `tests/test_remediation_r16.py` — :1076 version literal only.
- `tests/test_remediation_r9.py` — manifest key-list pin gains
  `quarantine_semantics` (required collateral, D1).

=== HANDOFF RETURN ===

TASK: LIVE-4 (zero-candidate discovery warning) + DOC-2 (quarantine_semantics manifest note)

BATTERY:
- python -m pytest tests -q            -> 637 passed, 1 skipped in 69.47s (PYTEST_EXIT=0)
- python -m pyflakes gemma_dataset_harvester.py tests qa_qc/probe_findings.py -> PYFLAKES_EXIT=0
- python qa_qc/probe_findings.py       -> 0/13 confirmed, DEFAULT_EXIT=1 (expected)
- python qa_qc/probe_findings.py --expect-fixed -> sentinel exit 0 (SENTINEL_EXIT=0)
- python qa_qc/tree_audit.py (prompt's --expect) -> FAIL scope (r9 unexpected, D1)
- python qa_qc/tree_audit.py (--expect + tests/test_remediation_r9.py) -> TREE_AUDIT: PASS, TREE_AUDIT_EXIT=0

CRITERIA:
- C1 (zero candidates, all sources empty): MET — exactly one WARNING naming
  category + query + "check search_query"; discovery_empty is True; no
  exception; all 17 zero-counters pinned + discovery_errors == []
  (tests/test_remediation_live4.py::test_zero_candidates_warn_once_and_set_flag)
- C2 (zero candidates + one source erroring): MET — warning still fires with
  the partial error riding the line; discovery_errors still lists the source;
  flag still set
  (test_zero_candidates_partial_outage_still_warns)
- C3 (non-empty candidates): MET — no ZERO-candidates WARNING, "discovery_empty"
  not in res (contrast leg proves the negative is not vacuous)
  (test_nonempty_candidates_no_warning_no_flag)
- C4 (all three sources failing): MET — RuntimeError("all rank sources
  failed", every source named) still raises before the LIVE-4 branch; no
  warning; flag never set (contrast leg pins the 2-of-3 vs 3-of-3 boundary)
  (test_all_sources_fail_still_raises_without_warning)
- C5 (harvest manifest carries the note): MET — real run() manifest has
  quarantine_semantics == _QUARANTINE_SEMANTICS_NOTE mentioning events / work
  queue / dedup / sha256(full_code) / not queue depth / 6,680 -> 4,745
  (test_harvest_manifest_carries_quarantine_semantics)
- C6 (revise manifest carries it too): MET — run(--revise) manifest carries the
  identical note (test_revise_manifest_carries_quarantine_semantics)

FILES_CHANGED:
- gemma_dataset_harvester.py — LIVE-4 branch :4250-4282; DOC-2 note :5305-5314;
  both writers :5874/:5929; logging-comment amendment :729-736; version bump
  :187/:680-682/:698
- tests/test_remediation_live4.py — new (6 tests)
- tests/test_remediation_r6.py — :434 version literal only
- tests/test_remediation_r16.py — :1076 version literal only
- tests/test_remediation_r9.py — :369-377 required collateral (D1)

TESTS_ADDED: 6 in tests/test_remediation_live4.py; all 6 fail at 5412a79
(6 failed, 0 passed, assertion/KeyError modes only — falsification executed in
a removed worktree with the file exactly as landed).

APPROACH: LIVE-4's root cause was a discovery contract gap — a no-match query
is a fetch_top_datasets SUCCESS (zero results != failure, the R-12 ruling), so
the silent-zero run was "correct" per contract yet hid the config bug; the fix
adds the operator-facing complement one block below the M-3 abort (which owns
the all-fail case), emitting one sanitized WARNING + the sparse summary flag
while leaving exit code, taxonomy and discovery_errors untouched. DOC-2's root
cause was a measurement-semantics ambiguity (6,680 events vs 4,745 unique
queue records); the fix is documentation-only at the manifest's existing
semantics-note surface, emitted identically by both writers. Version bump
follows the LIVE-1/LIVE-3 bump procedure (constant + docstring + comment block
+ the two sanctioned pins).

DEVIATIONS:
- D1 required collateral: tests/test_remediation_r9.py:369-377 — the DOC-2 key
  breaks the r9 manifest key-list pin (the prompt's --expect missed it; the
  637 expectation is unreachable without it). Edited per the adaptation
  precedent documented in that test; flagged for QAQC/auditor review.
- D2 falsifiability: C3/C4 strengthened with contrast legs (LIVE-3 D1
  precedent) so every test fails at base; meanings unchanged.
- D3 comment truthfulness: R-16 logging block :729-736 amended (its "library
  paths emit NOTHING" claim became false with the LIVE-4 warning).

RISKS: sparse discovery_empty key rides manifest["categories"] verbatim (only
present on empty-discovery runs); the warning line is 800-char bounded
(truncates a pathological config tail rather than emitting multi-line
output); C1-C4 call _configure_console_logging() directly (same module-global
mutation every run()-calling test already performs); not verified against the
live Hub.

UNVERIFIED: none beyond the live-Hub wording above; all battery commands were
executed and observed.

VERDICT: DONE — both deliverables implemented, falsified (6/6 fail at base),
battery green (637 passed, 1 skipped; pyflakes 0; probes 0/13 default exit 1;
sentinel exit 0; tree audit PASS with r9 added to --expect per D1).

## Auditor commit-gate rewords

Auditor verdict: APPROVE with two commit-gate documentation directives. Both
applied in `gemma_dataset_harvester.py` only — no code, literals, tests, or
other files touched.

**Hunk 1 — module docstring :163-169** (the false "library paths emit
nothing / no thread class logs at all" twin of the :731 comment; required
facts: the LIVE-4 exception, coordinator-thread only, after the discovery pool
has joined / before the row-loop pools exist, no worker ever logs):

```diff
 - Ops baseline (R-16, L-1..L-5 + L-8): every console line rides ONE
   module logger whose stdout handler run() installs — library paths
-  emit nothing (the R-14 coordinator/worker print-safety contract
-  is preserved and strengthened: no thread class logs at all), and
+  emit nothing except harvest_category's single LIVE-4 zero-candidate
+  WARNING (coordinator-thread only, emitted after fetch_top_datasets's
+  discovery pool has joined and before the row-loop pools exist; no
+  worker thread ever logs, so the R-14 coordinator/worker print-safety
+  contract is preserved), and
```

**Hunk 2 — R-16 (L-4) comment :736-738** ("before any pool exists" -> the
precise sequencing):

```diff
-# NOTHING — the sole, documented exception is harvest_category's LIVE-4
-# zero-candidate WARNING: coordinator-thread only, emitted before any
-# pool exists (the row-loop phases own the workers), so the R-14
+# NOTHING — the sole, documented exception is harvest_category's LIVE-4
+# zero-candidate WARNING: coordinator-thread only, emitted after
+# fetch_top_datasets's discovery pool has already joined and before the
+# row-loop pools exist (the row-loop phases own the workers), so the R-14
```

**Hunk 3 — LIVE-4 branch comment :4268-4271** (same precise sequencing, at the
warning's own site):

```diff
-    # discovery_errors semantics. Coordinator-thread only: this runs
-    # before any pool exists (the row-loop phases below own the workers),
-    # so the R-14 print-safety contract is not affected. The line is
+    # discovery_errors semantics. Coordinator-thread only: this runs
+    # after fetch_top_datasets's discovery pool has already joined and
+    # before the row-loop pools exist (the row-loop phases below own the
+    # workers), so the R-14 print-safety contract is not affected. The
+    # line is
```

Grep sweep (falsifiability of the reword): the only remaining "emit
nothing" line is docstring :165, which now carries the LIVE-4 exception
("emit nothing except harvest_category's single LIVE-4 zero-candidate"); no
"emit NOTHING/emit nothing without exception", "no thread class logs", or
"before any pool exists" claims remain anywhere in the module.

Verification (commands + observed results):
- `python -m pyflakes gemma_dataset_harvester.py tests qa_qc/probe_findings.py` -> PYFLAKES_EXIT=0
- `python -m pytest tests/test_remediation_live4.py -q` -> 6 passed
- `python -m pytest tests -q` -> 637 passed, 1 skipped in 55.97s

No commits made.
