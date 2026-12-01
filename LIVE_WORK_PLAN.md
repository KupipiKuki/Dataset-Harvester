# Post-closure live work plan

R-16 closed the audit backlog on 2026-11-29 (`12e46db`). This plan tracks defects
found by the first real Hub + local-model runs. The cycle rules are unchanged
(`handoffs/README.md`, `.opencode/skills/remediation-cycle/SKILL.md`); this file is
read alongside `AUDIT_REPORT.md` §6 for task IDs that are not audit tasks.

| ID | Priority | Task | Finding | Effort | Acceptance |
|---|---|---|---|---|---|
| **LIVE-1** | P1 — live yield | ✅ DONE 2026-11-29 — Strip one wrapping markdown code fence before AST/exec verification and record construction | `live/LIVE_RUN_NOTES.md` finding 2 | 0.5 dd | fenced Python records harvest instead of quarantining; regression tests; live re-run shows the quarantine drop |
| **LIVE-3** | P1 — live yield | ✅ DONE 2026-11-30 — Extract the **first** fenced markdown block when prose precedes it | `live/LIVE_RUN_NOTES.md` finding 1 (2026-11-30) | 0.5 dd | prose+fenced records harvest; fence-free text and the pure-wrapping case byte-identical; 12 regression tests; live re-run: corpus 13,009 → **13,657**, prose+fence quarantine 691 → **69** |
| **LIVE-4** | P3 — ops | ✅ DONE 2026-11-30 — Warn when every rank source returns zero candidates (silent `datasets_checked: 0`) | `live/LIVE_RUN_NOTES.md` finding 3 | 0.25 dd | one WARNING line naming the query + a sparse `discovery_empty` flag; exit code unchanged; no status/taxonomy change |
| **LIVE-5** | P1 — live yield | Fall back to the first available split/config on `Bad split` / `Config name is missing` (92 QA datasets lost) | `live/LIVE_RUN_NOTES.md` finding (2026-11-30 QA passes) | 0.5 dd | recovered datasets harvest; the chosen split/config recorded in `schema_json`; no fallback -> unchanged `LOAD_ERROR`; tests; live re-run shows the recovery |

**Roster decision D-13** (not a code task): `power_systems` discovers no code
corpora on the Hub (4 candidates, all rejected/load-error; 0 records). Decide
whether to drop it from `configs/production_categories.yaml` or replace it with a
curated source list. See `COMPLETION_SUBPLAN.md` §9 (2026-11-30).

---

## LIVE-1 — fence stripping before code verification

### Problem

Instruction-style datasets store code inside a markdown fence:

````
```python
print("hi")
```
````

`normalize_row` passes the raw target column to the record and to the
`python_ast_exec` verifier. The verifier executes the fence text, raises
`SyntaxError`, and the record is quarantined.

Live evidence (2026-11-29 smoke, `live/LIVE_RUN_NOTES.md`):

- 130 records quarantined; **103 from `flytech/python-codes-25k`**, 19 from
  `jtatman/python-code-dataset-500k`, 8 from
  `iamtarun/python_code_instructions_18k_alpaca`.
- All sampled `audit_failures` are `SyntaxError: invalid syntax (<unknown>, line 1)`.
- `flytech/python-codes-25k` therefore ends `HARVESTED_EMPTY`.
- The three raw-code datasets (Codeforces, python-github-code ×2) harvested with
  **zero** quarantines, isolating the cause to the fence.

### Required change

1. Add a pure helper `_strip_code_fence(text: str) -> str`:
   - removes **exactly one** wrapping pair: a leading fence line
     `^\s*```[A-Za-z0-9_+.#-]*\s*$` (optional language tag) and a trailing
     `^\s*```\s*$`, ignoring blank lines outside the pair;
   - normalizes `\r\n`/`\r` to `\n` **only in the stripped result**;
   - returns the input **byte-identical** when no wrapping pair is found;
   - never strips an internal fence (a string containing ``` inside code).
2. Apply it at the single choke point in `normalize_row`, immediately after
   `raw_target = str(row[target_col] or "").strip()` (`gemma_dataset_harvester.py`
   ~:1661), before both the raw-code slicing path and the record construction.
3. Return `[]` for a fenced block that is empty after stripping (same as today's
   empty-target behavior).
4. Bump `HARVESTER_VERSION` to `0.9.0-live1` and update the two literal pins:
   `tests/test_remediation_r6.py:434` and `tests/test_remediation_r16.py:1076`.

### Acceptance criteria (testable)

- A record whose target is ` ```python\nprint(1)\n``` ` yields one record with
  `full_code == "print(1)"` and passes `python_ast_exec`.
- Bare ` ```\nprint(1)\n``` ` behaves identically.
- CRLF fences strip to LF.
- Leading/trailing blank lines around the fence strip correctly.
- Unfenced `print(1)` is byte-identical to the pre-change output.
- A code string containing an internal ``` is not over-stripped.
- An empty fenced block yields no record.
- `is_raw_code_file=True` with a fenced full file slices the inner function
  (the fence is removed before `slice_python_functions`).
- Content hash is computed on the stripped code (split ownership follows the clean
  text).
- Full suite, pyflakes, probes (0/13, sentinel exit 0), and tree audit pass.
- Falsification: the new tests fail at the pre-change commit `12e46db` in a
  worktree.

### Live re-run (owner, after APPROVE)

The three affected state rows must be re-qualified. Either the version bump
re-enables them, or delete them explicitly (`flytech/python-codes-25k` is
`HARVESTED_EMPTY`; the other two are `HARVESTED` and would otherwise be skipped).
Then:

```powershell
python gemma_dataset_harvester.py --config live/smoke_categories.yaml --timeout 900
```

Expected: `flytech/python-codes-25k` yields records, and the 130-record quarantine
drops materially. Record the before/after in `live/LIVE_RUN_NOTES.md`.

### Fences

- No change to the 13 probe assertions.
- No test weakening; only the two version-literal pins may change.
- No new dependency.
- Do not commit; the orchestrator commits after APPROVE.
