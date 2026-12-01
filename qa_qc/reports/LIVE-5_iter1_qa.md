# LIVE-5 — iteration 1 — QA/QC verification report

Repo: `O:\Data\Programming\Github\Dataset Harvester`
Base commit: `e5acc9b` (the commit the coder started from; HEAD is still `e5acc9b` with the
change uncommitted in the working tree)
Verifier: QA/QC subagent (independent of the coder; **no source/test file was modified** —
the only files I wrote are under `qa_qc/reports/`).
Environment: Windows, Python 3.14.6, pytest 9.2.0, `datasets` 5.2.0 installed.

---

## 0. Verdict in one line

**VERDICT: FAIL** — every mandated battery item, every enumerated FAIL trigger and 57/57 of
my own independent adversarial checks pass, but the **config-set chain cannot complete against
the real `datasets` API**: the split seam is called with the repo id only, so for the very
datasets the task names as `Config name is missing` the fallback degrades back to `LOAD_ERROR`
and those datasets stay lost. Live-verified on 2/2 of the config-missing rows in the
production state DB (see §5).

---

## 1. Mandatory battery — commands, trimmed outputs

| # | Command | Expected | Observed | Result |
|---|---------|----------|----------|--------|
| 1 | `python -m pytest tests -q` | 676 passed, 1 skipped | `676 passed, 1 skipped in 65.25s (0:01:05)` | **PASS** |
| 2 | `python -m pytest tests/test_remediation_live5.py -v` | 14 passed | 14 collected / `14 passed in 0.87s` | **PASS** |
| 3 | `python -m pyflakes gemma_dataset_harvester.py tests` | 0 findings | no output, `exit 0` | **PASS** |
| 4 | `python qa_qc/probe_findings.py` | 0/13, exit 1 | 13 × `[INFO]` lines, `PROBES COMPLETE: 0/13 suspected defects confirmed.`, `exit 1` | **PASS** |
| 5 | `python qa_qc/probe_findings.py --expect-fixed` | exit 0 | `SENTINEL: all probes fixed (0 confirmed) - exit 0` | **PASS** |
| 6 | tree audit (command below) | PASS | `scope: PASS / byte-identity: PASS / eol: PASS` → `TREE AUDIT: PASS` | **PASS** |
| 7 | `python gemma_dataset_harvester.py --help` | exit 0 | full usage printed, `exit 0` | **PASS** |

Tree audit command exactly as briefed:

```
python qa_qc/tree_audit.py --expect "gemma_dataset_harvester.py,tests/test_remediation_r6.py,tests/test_remediation_r16.py,COMPLETION_SUBPLAN.md,LIVE_WORK_PLAN.md" --allow-untracked "tests/test_remediation_live5.py,.github/,pyproject.toml,handoffs/,configs/,docs/,live/,qa_qc/reports/" --ignore-untracked "qwen-filesystem-mcp-reference.md"
```

```
=== TREE AUDIT ===
[1] SCOPE   tracked modified : 5 (expected 5)  scope: PASS   untracked: 2 (all allowed)  untracked: PASS
[2] BYTE-IDENTITY  checked 438 tracked file(s); the only changes are the 5 declared file(s)  byte-identity: PASS
[3] EOL  checked 12 text file(s), 0 binary skipped  eol: PASS
=== VERDICT ===  TREE AUDIT: PASS
```

Probe regression watch: **every** probe line printed `[INFO]` — no probe that was previously
`INFO` flipped to `BUG-CONFIRMED`, and no probe line was `BUG-CONFIRMED` at all (0/13).

---

## 2. Acceptance-criteria audit (LIVE_WORK_PLAN.md row LIVE-5 + the task brief)

Acceptance row (LIVE_WORK_PLAN.md:13):
> recovered datasets harvest; the chosen split/config recorded in `schema_json`; no fallback ->
> unchanged `LOAD_ERROR`; tests; live re-run shows the recovery

| # | Criterion | Verdict | Evidence (independent of the coder's tests) |
|---|-----------|---------|--------------------------------------------|
| C1 | **Shared opener** replaces both hard-coded `split="train"` sites | PASS | `grep 'split="train"'` → **0 hits** in `gemma_dataset_harvester.py`; the only two open sites are `_preview_fetch` (L4301 → `_open_dataset_stream`, L4327) and the bulk open (L5028). One choke point `_open_dataset_stream` (L4207) serves both. |
| C2 | **Fallback to the first available split** | PASS | `_choose_fallback_split` (L4168): `["","test"]→"test"`, `["train","test"]→"train"`, `["test","train"]→"train"`, `["validation","test","validation"]→"validation"`, `["  ","test"]→"test"`, `["","  "]→None`, `[]→None`, `None→None`, non-string entries skipped. Unit **and** end-to-end: a loader raising `Bad split` for `train` recovers on `test` (preview **and** bulk). |
| C3 | **Fallback to the first available config** | PASS | `_choose_fallback_config` (L4192): `["","default"]→"default"`, `["squad","plain_text"]→"squad"`, `[]→None`, `None→None`, blanks skipped. End-to-end: a loader raising `Config name is missing` recovers with `name="default"`. |
| C4 | **The chosen split/config recorded in `schema_json` (accepted + EMPTY_DATASET, never LOAD_ERROR)** | PASS | accepted payload `{"split": "test"}` / `{"split":"test","config":"default"}`; EMPTY_DATASET payload `{"split":"test","config":"default"}`; LOAD_ERROR payload `{"license_warning":…, "error_detail":…}` with **no** `split`/`config` key (4 independent LOAD_ERROR shapes checked). |
| C5 | **No fallback → unchanged `LOAD_ERROR`** | PASS | 4 degradation shapes, all `LOAD_ERROR` with the *original* detail and no crash: no fallback (empty seam list), seam absent (`None`), seam raising, config seam raising. Status/backoff family untouched (`TRANSIENT_ERROR_STATUSES == ("GEMMA_ERROR","LOAD_ERROR")`). |
| C6 | **Taxonomy unchanged (11 codes)** | PASS | `len(_KNOWN_STATUS_CODES) == 11`; AST diff of `TERMINAL_STATUSES / ZERO_YIELD_STATUSES / TRANSIENT_ERROR_STATUSES / _KNOWN_STATUS_CODES / _STATUS_SUMMARY_KEYS / _REINTEGRATION_ROW_STATUSES / _RECOVERY_DEAD_LETTER_STATUSES / MAX_*_ATTEMPTS` against `e5acc9b` → **byte-identical**; **no new status-shaped string literal** anywhere in the module (`new=[]`). |
| C7 | **Retry bound ≤ 3 opens** | PASS | always-`Bad split` loader → 2 opens (direct and through the full harvest); config→split chain → 3 preview opens + 1 bulk open; repeated failures → 2 opens. Never > 3 per `_open_dataset_stream` call. |
| C8 | **Never harvest from a stream that did not open** | PASS | loader raising for *both* `train` and `test` → `LOAD_ERROR`, `records_saved=0`, **0 records** materialized in the output dir. The recovered case's single materialized record carries the `test`-stream content. |
| C9 | **Worker path (`workers > 1`)** | PASS | preview ran on `ThreadPoolExecutor-1_0`; every DB write (`record_result`, `claim_category_occurrence`, `store_schema_map`, `lookup_schema_map`) ran on `MainThread`; the seam was consulted on the worker thread (metadata only, no DB); the resolved split was adopted before the bulk open (`train`→`test` preview, then `test` bulk on `MainThread`). |
| C10 | **Tests (new regression file, non-vacuous)** | PASS | 14 tests; **falsification at `e5acc9b` with only `tests/test_remediation_live5.py` copied in → `14 failed, 0 passed`** (failures are `AttributeError: module … has no attribute '_choose_fallback_split' / 'hf_get_dataset_split_names'`). Re-run by me in a clean `git worktree` at `e5acc9b` (worktree removed afterwards). |
| C11 | **No status/taxonomy change; no new status** | PASS | see C6; no new status literal; the manifest dataset-entry projection is unchanged (no `split`/`config` key leaks into the manifest — verified in `_manifest…` entry builder L5780-5810). |
| C12 | **live re-run shows the recovery** (operator step, fenced — not executed by the coder and not by me) | NOT EXECUTED (fence) | I did perform **read-only** Hub metadata probes to test the fix's live viability (§5) — no harvest, no DB write, no corpus write. |
| C13 | **A config-set dataset whose chosen config has no `train` split is recovered** (implied by "falls back to the first available split **and/or config**" and by the named `Config name is missing (7)` population) | **FAIL** | The split seam is called with the repo id only (`gemma_dataset_harvester.py:4267` → `hf_get_dataset_split_names(ds_id)`), but the real API (`datasets/inspect.py::get_dataset_split_names(path, config_name=None)` → `get_dataset_config_info(path, config_name=…)`) **raises** `ValueError: Config name is missing.` for config-set datasets. Live-verified on both config-missing rows of the production DB → the opener degrades to `LOAD_ERROR` and the dataset stays lost. See §5 / F1. |

---

## 3. Adversarial checks (my own, independent of the coder's test file)

Harness: `qa_qc/reports/live5_iter1_adversarial.py` (57 checks; doubles re-derived from the task
brief, not copied from `tests/test_remediation_live5.py`).

```
ADVERSARIAL SUMMARY: 57/57 checks passed
```

| Mandated adversarial check | Result | Evidence (trimmed) |
|---|---|---|
| **Retry bound** — loader raising `Bad split` on every call | PASS | direct: `opens=2 [(None,'train'),(None,'test')]`, last error raised (`ValueError("Bad split: train. Available splits: ['test']")`); full harvest: `opens=2`, `status=LOAD_ERROR`, `error_detail` = the last error, `records_saved=0`, 0 records materialized |
| **No wrong stream** — double raising for `train`, yielding only for `test` | PASS | call log `[(None,'train'),(None,'test'),(None,'test')]` (preview fallback + bulk reuse); the one materialized record carries `TEST-STREAM-ROW-ONLY`; `payload['split']=='test'` |
| **No wrong stream** — loader raising for *both* | PASS | `status=LOAD_ERROR`, `records_saved=0`, `datasets_harvested=0`, 0 records in the output dir |
| **Chooser edge cases** | PASS | `["","test"]→"test"`, `["train","test"]→"train"`, `[]→None`, `None→None`, `["test","test"]→"test"`, `["validation","test","validation"]→"validation"`, `["  ","test"]→"test"`, `["","  "]→None`; config: `["","default"]→"default"`, `["a","a"]→"a"`, `[]→None`, `None→None`; non-string entries skipped, no crash |
| **Seam absent** | PASS | 1 open, `LOAD_ERROR`, original detail |
| **Seam raising** | PASS | 1 open, `LOAD_ERROR`, **original** detail (no crash, no masking) |
| **Seam returns the current split** | PASS | **no retry** (1 open), `LOAD_ERROR` |
| **Config seam raising** | PASS | 1 open, `LOAD_ERROR`, original detail |
| **Config→split chain** | PASS (unit) / **FAIL (live, F1)** | unit: `[(None,'train'),('default','train'),('default','test'),('default','test')]`, both `split`+`config` recorded; live: the chain cannot complete for config-set datasets (§5) |
| **Recording** — accepted / EMPTY_DATASET carry `split` (+`config`); LOAD_ERROR never; healthy `train` has no `name` kwarg and no seam call | PASS | accepted `{"split":"test"}`; EMPTY `{"split":"test","config":"default"}`; LOAD_ERROR `{"license_warning":…,"error_detail":…}`; healthy: strict-signature loader (no `name` parameter) → `HARVESTED`, `seam_calls={}`, `payload={"split":"train"}`, no `config` key |
| **Worker path** (`workers > 1`) | PASS | preview on `ThreadPoolExecutor-1_0`; all DB writes on `MainThread`; split adopted before the bulk open; `datasets_harvested=1` |
| **Taxonomy** | PASS | 11 codes; `TRANSIENT_ERROR_STATUSES == ("GEMMA_ERROR","LOAD_ERROR")`; constants byte-identical to `e5acc9b`; no new status-shaped literal |
| **Non-vacuity** | PASS | `git worktree` at `e5acc9b` + only the new test file → **`14 failed`** (0 passed) |

---

## 4. Scope check

```
$ git status --short
 M COMPLETION_SUBPLAN.md          <- orchestrator-owned (declared in the brief)
 M LIVE_WORK_PLAN.md              <- orchestrator-owned (declared in the brief)
 M gemma_dataset_harvester.py     <- coder
 M tests/test_remediation_r16.py   <- coder (version literal only)
 M tests/test_remediation_r6.py    <- coder (version literal only)
?? qa_qc/reports/LIVE-5_iter1_coder.md   <- coder report
?? tests/test_remediation_live5.py       <- coder (new tests)
?? qa_qc/reports/live5_iter1_adversarial.py, live5_live_error_strings.py,
   live5_live_open_probe.py, live5_live_config_chain_probe.py, live5_empty_dataset_shape.py
                                   <- QA/QC evidence scripts (mine, allowed path)
```

* `git diff --stat` → `gemma_dataset_harvester.py | 257 +++--`, `tests/test_remediation_r6.py | 2 +-`,
  `tests/test_remediation_r16.py | 2 +-` — the two test diffs are **only** the version literal
  `0.9.0-live6 → 0.9.0-live7` (the pinned manifest run-header check); **no existing assertion was
  weakened, deleted or skipped**.
* `COMPLETION_SUBPLAN.md` / `LIVE_WORK_PLAN.md`: the diffs are the LIVE-5 row and the
  "adopted, in cycle" acceptance wording — orchestrator-owned, as the brief states. **No genuine
  coder-scope issue found.**
* Tree audit: PASS (scope, byte-identity, EOL) — including with my own QA artifacts present.

**Scope verdict: CLEAN.**

---

## 5. Live / real-API evidence (read-only; no harvest, no DB write, no corpus write)

This is the decisive section. Evidence scripts:
`qa_qc/reports/live5_live_error_strings.py`, `live5_live_open_probe.py`,
`live5_live_config_chain_probe.py`.

### 5.1 The matcher hits the REAL production error strings (from `harvester_state.db`)

121 `LOAD_ERROR`/`ERROR_EXHAUSTED` rows in the production state DB; distinct `error_detail`
prefixes (top rows):

```
 64 | "Bad split: train. Available splits: ['test']"
 19 | "Bad split: train. Available splits: ['dev', 'test']"
  5 | "Bad split: train. Available splits: ['dev']"
  2 | "Bad split: train. Available splits: ['validation']"
  1 | "Bad split: train. Available splits: ['filedata']"
  1 | "Config name is missing.\nPlease pick one among the available configs: ['jan', 'ap…"
  1 | "Config name is missing.\nPlease pick one among the available configs: ['corpus', …"
rows whose detail matches a LIVE-5 matcher substring: 99/121   (the other 22 are unrelated
failures: missing decoders, missing data files, cast errors, JSON parse errors)
```

Cross-checked against the installed library (`datasets` 5.2.0):
`builder.py:1140/1158/1165` → `raise ValueError(f"Bad split: {split}. Available splits: …")`;
`builder.py:534-538` → `raise ValueError("Config name is missing." f"\nPlease pick one among the
available configs: …")`. Both substrings the matcher uses are the **literal** production
messages. ✔

### 5.2 The dominant class recovers live (root cause really fixed)

```
=== joey234/mmlu-college_physics-neg-prepend ===
  pre-fix open(split='train') -> ValueError: Bad split: train. Available splits: ['dev', 'test']
  matcher 'bad split' hits: True
  LIVE-5 fallback open(split='dev'): OK, row keys=['answer', 'choices', …]
```
and the metadata seam resolves exactly the right split:
`get_dataset_split_names('scorpionjacketguy/physics-course-vids') -> ['test']` (64 of the 91
`Bad split` rows are this exact dataset), `get_dataset_split_names('joey234/mmlu-college_physics-neg-prepend') -> ['dev','test']`.

⇒ For the **92-row `Bad split` population the remediation genuinely works against the live Hub.**

### 5.3 F1 — the config-set chain cannot complete (the `Config name is missing` population)

The two `Config name is missing` rows of the production DB are
`vidore/vidore_v3_physics` and `PhysicsWallahAI/JEE-Main-2025-Math`. Live metadata + one
read-only open each:

```
=== vidore/vidore_v3_physics ===
  get_dataset_split_names(repo) -> ValueError: Config name is missing.
        Please pick one among the available configs: ['corpus','documents_metadata','qrels','queries']
  configs: ['corpus','documents_metadata','qrels','queries'] | implementation would choose: corpus
  get_dataset_split_names(repo, 'corpus') -> ['test']          <-- the shape that WOULD work
  open(name='corpus', split='train') -> ValueError: Bad split: train. Available splits: ['test']
  matcher 'bad split' hits: True

=== PhysicsWallahAI/JEE-Main-2025-Math ===
  get_dataset_split_names(repo) -> ValueError: Config name is missing.
        Please pick one among the available configs: ['jan','apr']
  configs: ['jan','apr'] | implementation would choose: jan
  get_dataset_split_names(repo, 'jan') -> ['test']              <-- the shape that WOULD work
  open(name='jan', split='train') -> ValueError: Bad split: train. Available splits: ['test']
  matcher 'bad split' hits: True
```

Why the implementation loses these:

1. open `(ds, split="train")` → `Config name is missing` → config seam → `get_dataset_config_names(ds)`
   → `['corpus', …]` → **config resolved** → retry `open(ds, name="corpus", split="train")`.
2. that open raises `Bad split: train. Available splits: ['test']` → the split-class branch fires
   → the split seam is consulted as `hf_get_dataset_split_names(ds_id)`
   (`gemma_dataset_harvester.py:4267`) — **without the config that was just resolved**.
3. the real `get_dataset_split_names(path)` → `get_dataset_config_info(path, config_name=None)`
   raises `ValueError: Config name is missing.` → the implementation's `except Exception: raise last_error`
   → `LOAD_ERROR` with the `Bad split` detail.

The dataset is readable and a correct fallback exists (`name='corpus', split='test'`), but the
opener cannot reach it: the split seam is *structurally* config-blind.
The coder's unit test `test_full_chain_config_then_split_harvested_records_both` passes only
because its stubbed seam accepts a repo id and answers unconditionally — a test double that
cannot reproduce the production API's contract (the classic "green test / real-world hole").

Scope of the loss: the `Bad split` population (91 of the 99 matching rows) recovers; the
`Config name is missing` population (7 rows per the task statement; 2/2 sampled here) does **not**.

---

## 6. Spot-check quality (code reading)

Read in full: `_choose_fallback_split` (L4168), `_choose_fallback_config` (L4192),
`_open_dataset_stream` (L4207-4299), `_preview_fetch` (L4301-4346), the coordinator adoption
(L4779-4827), the bulk open + recording (L5027-5043, L5256-5277), `_HarvestPlanItem`
(L4094-4165), `record_result` (L1150-1256), the manifest entry builder (L5762-5810).

**Good**

* No special-casing of probe/test inputs: the fallback logic is a generic state machine over the
  error *message*, the seam answer and the current request shape; nothing keys off a dataset id,
  a category or a test name.
* No swallowed exceptions: every `except Exception` around the seams **re-raises the original
  stream error** (`raise last_error`), so the LOAD_ERROR detail stays truthful; the outer
  `except Exception` in `_preview_fetch` converts to the bounded `(None, str(exc)[:500], None, None)`
  exactly as before.
* Public behaviour changes are confined to the two open sites + the `schema_json` payload.
  `_preview_fetch`'s return arity changed (3 → 4) — it has exactly **one** call site (L4775) and
  one consumer (L4779), both updated; `grep` confirms no other caller.
* `name=` is passed only when a config was chosen, so every pre-existing test double with the
  `(ds_id, split, streaming)` signature keeps working (verified by the whole suite staying green).
* The recorded split/config come from the stream **actually consumed** (`record_split,
  record_config` = the bulk open's own return values), not from the preview's guess.
* The `split`/`config` keys are appended **after** the verdict merge, so a schema map can never
  shadow them.
* No consumer collision: the only `["split"]` / `.get("split")` reads in the module are from
  `content_index` rows (train/eval ownership), never from `schema_json`; the manifest entry
  projection is untouched.

**Observations (non-blocking, no verdict impact)**

* O1 — `_choose_fallback_split` returns whitespace-padded names **verbatim** (`"  test  "` →
  `"  test  "`); blank-only entries are skipped but names are not stripped. Harmless in practice
  (Hub split names are not padded) and arguably the faithful thing to pass through.
* O2 — the ≤3-open ceiling is **per `_open_dataset_stream` call**; a dataset that fails the
  preview and is re-entered at the bulk stage could see 3 + 3 opens. Bounded, documented in the
  docstring, and the bulk stage only runs after a successful preview.
* O3 — the EMPTY_DATASET payload now always carries `"split"` (before: `item.license_note or None`
  → stored as `json.dumps({})` = `"{}"`). The column was **already** a JSON object (never NULL) —
  `record_result` does `json.dumps(dict(schema_map or {}))` — so this is a content change only,
  not a structural/schema change; no test pinned the old shape and no consumer treats
  `schema_json` presence as a signal (the production DB currently has 0 `EMPTY_DATASET` rows).
* O4 — the `split` schema_json key coexists with the corpus train/eval "split" vocabulary; see
  "no consumer collision" above. Informational only.
* O5 — leftover worktree metadata under `.git/worktrees/` (`live5-falsify-qa` — mine,
  `n2i3_base` — the coder's): untracked, inside `.git/`, `git worktree list` shows only the main
  checkout, tree audit unaffected. Housekeeping only.

---

## 7. Failures (numbered, with evidence and required change)

### F1 — The config→split fallback is structurally config-blind: the `Config name is missing` population is NOT recovered live

**Evidence**

* Implementation: `gemma_dataset_harvester.py:4267`
  `chosen = _choose_fallback_split(hf_get_dataset_split_names(ds_id))` — the split seam receives
  **only the repo id**, never the config that `_open_dataset_stream` has already resolved
  (`current_config`, assigned at L4290 from the config seam at L4286).
* Real API: `datasets 5.2.0`, `inspect.py::get_dataset_split_names(path, config_name=None, …)`
  delegates to `get_dataset_config_info(path, config_name=config_name, …)`, which for a config-set
  dataset raises `ValueError: Config name is missing.` → the seam raises → the implementation's
  `except Exception: raise last_error` degrades to `LOAD_ERROR`.
* Live-verified on **2/2** of the `Config name is missing` rows in the production state DB
  (`vidore/vidore_v3_physics`, `PhysicsWallahAI/JEE-Main-2025-Math`): the implementation's second
  attempt `open(name=<chosen config>, split='train')` raises
  `Bad split: train. Available splits: ['test']`, the correct fallback exists and is discoverable
  (`get_dataset_split_names(repo, 'corpus') -> ['test']`, `get_dataset_split_names(repo, 'jan') -> ['test']`),
  but the config-blind seam call raises instead of answering ⇒ both datasets stay `LOAD_ERROR`
  after the remediation, i.e. exactly the pre-LIVE-5 outcome for the population the task names.
* The coder's chain test cannot catch it: its stubbed split seam answers unconditionally
  (`_patch_seams`), so the unit-level chain is green against a contract the real API does not have.

**Impact** — the task statement's second population (`Config name is missing`, 7 rows) stays
lost; the acceptance "recovered datasets harvest" is only met for the `Bad split` population
(91 of the 99 matching rows). No crash, no wrong data, no taxonomy change — the degradation is
safe — but the yield goal is only partially delivered, and the limitation is **not** disclosed in
the coder's report (the report's RISKS section lists only the substring-matching and
metadata-round-trip costs).

**Required change (minimal, one seam + one call site + one test)**

1. Widen the split seam so it can be config-aware, e.g. import it as
   `hf_get_dataset_split_names` and call it as
   `hf_get_dataset_split_names(ds_id, config_name=current_config)` when `current_config` is not
   `None`, falling back to `hf_get_dataset_split_names(ds_id)` otherwise
   (`datasets.get_dataset_split_names` accepts `config_name` as its 2nd parameter); keep the
   existing "seam raises → re-raise the original stream error" degradation, so the behaviour is
   unchanged for non-config datasets and for the "no seam" world.
2. Extend the chain so the *config-scoped* split is used for the retry
   (the retry already passes `current_config` to the loader — the only change needed is the seam
   call).
3. Add a regression test whose split seam **raises when called without a config name** (mimicking
   the real API: `get_dataset_split_names(repo)` → `ValueError("Config name is missing.")`) and
   answers `['test']` when the config is supplied; pin that the chain then recovers
   `split='test'` + `config='corpus'` within ≤ 3 opens. Without this test the gap can regress.
4. Re-state the residual limitation in the coder report (config-scoped split enumeration is the
   only way to complete the chain for config-set datasets).

**Note for the auditor** — this is a *scope-completion* failure of the named
`Config name is missing` population, not a safety defect: the retry bound, the no-wrong-stream
guarantee, the taxonomy and the LOAD_ERROR semantics are all clean and independently verified.

---

## 8. Artifacts written by QA/QC (all under `qa_qc/reports/`, none touch source/tests)

| File | Purpose |
|---|---|
| `LIVE-5_iter1_qa.md` | this report |
| `live5_iter1_adversarial.py` | 57 independent adversarial checks (retry bound, wrong-stream, choosers, seams, chain, recording, worker path, taxonomy, falsification inputs) |
| `live5_live_error_strings.py` | production `LOAD_ERROR` error-detail census vs the LIVE-5 matcher substrings |
| `live5_live_open_probe.py` | read-only live open of one `Bad split` dataset (pre-fix error + fallback shape) |
| `live5_live_config_chain_probe.py` | read-only live probe of the config-set chain (F1 evidence) |
| `live5_empty_dataset_shape.py` | production `EMPTY_DATASET` schema_json shape census (O3) |
| *(iteration 2)* `live5_iter2_adversarial.py` | 66 independent checks: the 57 iteration-1 checks re-run (with the fixed harness) + 9 new config-aware-seam checks (J1-J9) |
| *(iteration 2)* `live5_iter2_live_open_probe.py` | read-only live `_open_dataset_stream` probe on the real loader/seams (3 datasets) — the iteration-1 F1 closure evidence |
| *(iteration 2)* `live5_iter2_falsify_iter1_module.py` | targeted falsification: the reconstructed iteration-1 (config-blind) module + the 15-test file → 1 failed / 14 passed |

---
---

# ITERATION 2 — re-review (2026-11-30)

Iteration-1 FAIL F1 (the config-blind split seam) is the only open finding. The coder applied
the two required changes. This section records the iteration-2 verification; §1-§8 above stand
as the iteration-1 record.

## 9.1 Per-change verdict (the two required changes)

| # | Required change | Verdict | Evidence |
|---|-----------------|---------|----------|
| A | The split fallback calls `hf_get_dataset_split_names(ds_id, config_name=current_config)` when a config is known, repo-only otherwise | **PASS** | Module `gemma_dataset_harvester.py` L4281-4286: `if current_config is not None: split_names = hf_get_dataset_split_names(ds_id, config_name=current_config) else: split_names = hf_get_dataset_split_names(ds_id)`. **The config name is threaded ONLY into the split-seam call**: the loader call (L4258-4261, `name=` only when a config is known) and the config-seam call (L4306, `hf_get_dataset_config_names(ds_id)` — the real API has no config parameter) are unchanged. Normalized diff of the reconstructed iteration-1 module vs the current module = **exactly those 5 lines** (`qa_qc/reports/live5_iter2_falsify_iter1_module.py` reconstruction): no other behavioral delta. **The degradation is unchanged**: `except Exception: raise last_error` (L4288-4291) still re-raises the ORIGINAL stream error, the `chosen != current_split` no-retry rule (L4292-4295) is intact, and the ≤3-open ceiling is intact. |
| B | New regression test with the real API contract | **PASS** | `tests/test_remediation_live5.py:325-389` `test_split_fallback_seam_is_config_aware`: the split-seam double raises `ValueError("Config name is missing.")` when `config_name is None` and answers `["test"]` when it is supplied (the real `datasets` contract); pins the 3-open chain `(None,"train") → ("corpus","train") → ("corpus","test")` + the bulk `("corpus","test")`, `split_seam_calls == ["corpus"]` (**exactly one** consultation, **with** the config), status `HARVESTED`, `schema_json` `split="test"` + `config="corpus"`. |
| C | No other behavior change | **PASS** | §9.4 re-runs all 57 iteration-1 adversarial checks unchanged (66/66 total); §9.5 targeted falsification shows the 14 iteration-1 tests still pass against a module whose only difference is the reverted hunk. `HARVESTER_VERSION` stays `0.9.0-live7` (iteration 1 was never committed — correct, no double bump). |

## 9.2 Battery (both interpreters)

| # | Command | Expected | Observed | Result |
|---|---------|----------|----------|--------|
| 1 | `python -m pytest tests -q` (3.14.6) | 677 passed, 1 skipped | `677 passed, 1 skipped in 69.73s` | **PASS** |
| 2 | `python -m pytest tests -q` (3.11.18 venv) | 676 passed, 2 skipped | `676 passed, 2 skipped in 67.03s` — the 2 skips are pre-existing and unrelated to LIVE-5: `test_remediation_r15.py:402` (optional `dataset_freshness_auditor` module absent) and `test_remediation_r15.py:1442` (the known 3.11 tokenizer pin) | **PASS** |
| 3 | `pytest tests/test_remediation_live5.py -v` (3.14) | 15 passed | `15 passed in 1.06s` | **PASS** |
| 4 | `pytest tests/test_remediation_live5.py -v` (3.11) | 15 passed | `15 passed in 1.36s` | **PASS** |
| 5 | `python -m pyflakes gemma_dataset_harvester.py tests` (3.14) | 0 | no output, `exit 0` | **PASS** |
| 6 | `python -m pyflakes gemma_dataset_harvester.py tests` (3.11) | 0 | no output, `exit 0` | **PASS** |
| 7 | `python qa_qc/probe_findings.py` (3.14 / 3.11) | 0/13, exit 1 | `PROBES COMPLETE: 0/13 suspected defects confirmed.`, `exit 1` on both | **PASS** |
| 8 | `python qa_qc/probe_findings.py --expect-fixed` (3.14 / 3.11) | exit 0 | `SENTINEL: all probes fixed (0 confirmed) - exit 0` on both | **PASS** |
| 9 | tree audit (declared command) | PASS | `scope: PASS / byte-identity: PASS / eol: PASS` → `TREE AUDIT: PASS` (untracked 11, all allowed) | **PASS** |

No probe flipped to `BUG-CONFIRMED` (all 13 remain `INFO`); no regression probe re-confirmed.

## 9.3 Live probes against the FIXED module (read-only — no harvest, no DB write, no corpus write, no rows pulled)

`qa_qc/reports/live5_iter2_live_open_probe.py` calls the **real** `_open_dataset_stream` with the
**real** `datasets.load_dataset` loader and the **real** metadata seams (spied, delegating):

```
=== vidore/vidore_v3_physics ===
  resolved: split='test' config='corpus'  (5.4s)
  split seam calls  : [('vidore/vidore_v3_physics', 'corpus')]      <- WITH config_name
  config seam calls : [('vidore/vidore_v3_physics', '<none>')]      <- repo-only (correct)
  EXPECT split='test' config='corpus' config_aware_seam=True -> PASS
=== PhysicsWallahAI/JEE-Main-2025-Math ===
  resolved: split='test' config='jan'  (2.3s)
  split seam calls  : [('PhysicsWallahAI/JEE-Main-2025-Math', 'jan')]   <- WITH config_name
  config seam calls : [('PhysicsWallahAI/JEE-Main-2025-Math', '<none>')]
  EXPECT split='test' config='jan' config_aware_seam=True -> PASS
=== joey234/mmlu-college_physics-neg-prepend ===      (the dominant Bad-split class)
  resolved: split='dev' config=None  (1.4s)
  split seam calls  : [('joey234/mmlu-college_physics-neg-prepend', '<none>')]  <- REPO-ONLY
  config seam calls : []
  EXPECT split='dev' config=None config_aware_seam=False -> PASS

LIVE PROBE SUMMARY: 3/3 datasets resolved as expected      (script exit 0)
```

* The two datasets that the iteration-1 FAIL named (`vidore/vidore_v3_physics`,
  `PhysicsWallahAI/JEE-Main-2025-Math` — the `Config name is missing` rows of the production
  state DB) now resolve to the correct `(split, config)` and the split seam is consulted **with**
  `config_name`. **Iteration-1 F1 is closed, live.**
* The dominant `Bad split` class still resolves **repo-only** (`split='dev'`, `config=None`) —
  the non-config path is unchanged.
* The iteration-1 live census still holds: 99/121 production `LOAD_ERROR` rows match a LIVE-5
  matcher substring (`Bad split: …` / `Config name is missing.…`); the other 22 are unrelated
  failures (missing decoders, missing data files, cast/JSON errors).

## 9.4 Adversarial re-checks — `qa_qc/reports/live5_iter2_adversarial.py`

```
ADVERSARIAL SUMMARY: 66/66 checks passed
```

| Mandated iteration-2 check | Verdict | Evidence |
|---|---|---|
| Retry bound ≤ 3 | **PASS** | always-`Bad split` → 2 opens; config-set chain → `opens=[(None,'train'), ('corpus','train'), ('corpus','test')]` (3 preview opens, then LOAD_ERROR); full harvest never exceeds 3 preview opens |
| A seam that raises only when `config_name is None` and returns `[]` with it → LOAD_ERROR | **PASS** | `status=LOAD_ERROR`, `error_detail` = the ORIGINAL `Bad split…`, `records_saved=0`, `datasets_harvested=0`, seam called with `config_name='corpus'` (J4) |
| A config-aware seam that itself raises → LOAD_ERROR | **PASS** | `status=LOAD_ERROR`, original detail, no crash (J6) |
| No record from a failed stream | **PASS** | 0 records materialized in the output dir; no `split`/`config` keys on the LOAD_ERROR payload (J5); a loader raising for both splits → `LOAD_ERROR`, 0 records (B4/B5) |
| Taxonomy unchanged | **PASS** | 11 codes; `TRANSIENT_ERROR_STATUSES == ("GEMMA_ERROR","LOAD_ERROR")`; every taxonomy constant byte-identical to `e5acc9b`; **no new status-shaped string literal** (`new=[]`) (H1-H5) |
| The config reaches ONLY the split seam | **PASS** | J3: the config seam was called `['<none>']` (never given a config_name); J9: the loader call shape is unchanged `[(None,'train'), ('corpus','train'), ('corpus','test'), ('corpus','test')]` |
| The split seam receives the resolved config exactly once | **PASS** | J2: `split seam config_names=['corpus']` (one consultation, with the config) |
| All 57 iteration-1 checks re-run | **PASS** | retry bound, wrong-stream, choosers, seam absent/raising/equal-to-current, config-seam raising, recording surface, worker path (all DB writes on `MainThread`), taxonomy — unchanged and green |

## 9.5 Falsification

| Falsification | Expected | Observed | Result |
|---|---|---|---|
| `git worktree` at `e5acc9b` + **only** `tests/test_remediation_live5.py` | 15 failed / 0 passed | `15 failed in 0.49s` (failures are `AttributeError: module … has no attribute '_choose_fallback_split' / 'hf_get_dataset_split_names'`) | **PASS** |
| **Targeted**: the reconstructed **iteration-1** (config-blind) module + the 15-test file | the NEW test must FAIL there; the other 14 must still pass | `1 failed, 14 passed` — `FAILED …::test_split_fallback_seam_is_config_aware` with `assert 0 == 1` (the dataset was not recovered) | **PASS** — the new test is sensitive to exactly the iteration-1 defect, and the iteration-2 change broke no iteration-1 behaviour |

## 9.6 Scope

```
$ git status --short
 M COMPLETION_SUBPLAN.md          <- orchestrator-owned (declared)
 M LIVE_WORK_PLAN.md              <- orchestrator-owned (declared)
 M gemma_dataset_harvester.py     <- coder (LIVE-5 module; iteration-2 delta = the 5-line config-aware seam hunk + its docstring/comment)
 M tests/test_remediation_r16.py   <- coder (version literal only, unchanged since iteration 1)
 M tests/test_remediation_r6.py    <- coder (version literal only, unchanged since iteration 1)
?? tests/test_remediation_live5.py       <- coder (15 tests: the 14 iteration-1 tests + the new config-aware one)
?? qa_qc/reports/…                        <- coder report + QA/QC evidence scripts
```

* `git diff --stat` → `gemma_dataset_harvester.py | 277`, `tests/test_remediation_r6.py | 2 +-`,
  `tests/test_remediation_r16.py | 2 +-` (the two test diffs remain **only** the version literal
  `0.9.0-live6 → 0.9.0-live7`; no assertion weakened, deleted or skipped).
* The test file's 14 iteration-1 test bodies are unchanged; the only edits are the `_patch_seams`
  stub gaining the real-API `config_name=None` parameter and the added 15th test.
* Tree audit PASS (scope / byte-identity / EOL) with the declared command.
* **Scope verdict: CLEAN.**

## 9.7 Observations (non-blocking, no verdict impact)

* **O6 (doc nit)** — the test file's header docstring still reads "Pinned here (tests 1-14)"
  although the file now holds **15** tests; the new test is not mentioned in that enumeration.
* **O7 (QA harness correction, disclosed)** — my iteration-1 harness had a bug: `_run()`
  defaulted to installing an empty `_Seams()`, which **replaced** a caller-installed seam. That
  made the iteration-1 check D1 ("seam absent") actually exercise "seam present, answering
  `None`", and it made my first iteration-2 J-checks see no seam at all (6 spurious failures that
  were my harness, not the module). The harness is fixed in
  `qa_qc/reports/live5_iter2_adversarial.py` (`seams=None` now means "leave the module seams as
  the caller set them"); with the fix, the **true** absent-seam path is re-verified (D1: 1 open,
  `LOAD_ERROR`, original detail) and no iteration-1 verdict changes. The iteration-1 artifact is
  left as-is for audit history.
* **O8 (compat consequence, safe)** — the split seam is now called with the `config_name=`
  keyword. A **legacy 1-arg** seam double (a third-party mock, or an older test double) raises
  `TypeError` inside the seam → the module's `except Exception: raise last_error` degrades to
  `LOAD_ERROR` with the original detail — no crash, no wrong harvest (verified: check J8). The
  real API accepts `config_name`, so production is unaffected.
* **O9 (housekeeping)** — the falsification worktrees could not have their `.git/worktrees/*`
  metadata deleted on Windows (file lock); `git worktree list` shows only the main checkout and
  the tree audit is unaffected.

## 9.8 Iteration-2 verdict

**VERDICT: PASS** — iteration-1 F1 is closed: the config-aware split-seam call is implemented
exactly as required (threaded into the split seam only, degradation and retry bound unchanged)
and is **live-verified** on both previously-unrecoverable production datasets
(`vidore/vidore_v3_physics` → `test`/`corpus`, `PhysicsWallahAI/JEE-Main-2025-Math` → `test`/`jan`,
with the seam called **with** `config_name`), while the dominant `Bad split` class still resolves
repo-only. The new test is targeted (it fails on the reconstructed iteration-1 module and passes
now) and the whole file is red on the base commit (15 failed / 0 passed). Battery green on 3.14
(677/1) and 3.11 (676/2, both skips pre-existing and unrelated), pyflakes 0 on both, probes 0/13
with the sentinel green, tree audit PASS, 66/66 independent adversarial checks, taxonomy frozen at
11 with no new status literal, and no record can be harvested from a stream that did not open.
