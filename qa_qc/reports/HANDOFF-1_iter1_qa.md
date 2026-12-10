# HANDOFF-1 iteration 1 — QAQC report

## 1. Header

- Task: HANDOFF-1 — HF discovery metadata + opt-in `--discovery-config` filter
- Role: QAQC (Mistral Large 4; coder was GLM-5.3-Flash). Independent verifier; no source/test/probe/config was modified.
- Mode: A (repo access + shell)
- Base commit / HEAD at return: `53ca89b778ad4c197bf47378d6e0fe4df20ddcba` (no commit/stash/checkout performed)
- Date: 2026-12-08
- Tree state: 3 modified (`gemma_dataset_harvester.py`, `tests/test_remediation_r8.py`, `tests/test_remediation_r15.py`), 13 untracked (all inside the allowed sets `handoffs/`, `qa_qc/reports/`, `tests/test_discovery_filter.py` — including this report and my evidence probes)
- Scratch: my own base worktree `C:\Users\jmc53\AppData\Local\Temp\opencode\handoff1-qa\wt-base` @ `53ca89b`; harnesses/logs under `C:\Users\jmc53\AppData\Local\Temp\opencode\handoff1-qa\`; evidence scripts + live-probe JSON under `qa_qc/reports/HANDOFF-1_iter1_qa_*.py|json`.

## 2. Commands run + trimmed output

All run with cwd `C:\Git\Dataset Harvester` unless noted.

```
# command: python -m pytest tests -q            # exit 0
........................................................................ [ 72%]
........................................................................ [100%]
990 passed, 1 skipped in 110.41s (0:01:50)

# command: python -m pyflakes gemma_dataset_harvester.py tests/test_discovery_filter.py   # exit 0, no output

# command: python gemma_dataset_harvester.py --help   # exit 0
... [--discovery-config PATH] ...
  --discovery-config PATH
    HANDOFF-1: path to an optional discovery-filter config file (YAML) ...

# command: python qa_qc/probe_findings.py --expect-fixed   # exit 0
PROBES COMPLETE: 0/13 suspected defects confirmed.
SENTINEL: all probes fixed (0 confirmed) - exit 0

# command: python qa_qc/tree_audit.py --expect "gemma_dataset_harvester.py,tests/test_remediation_r8.py,tests/test_remediation_r15.py" --allow-untracked "tests/test_discovery_filter.py,handoffs/,qa_qc/reports/"   # exit 0
[1] SCOPE   tracked modified : 3 (expected 3)  -> scope: PASS; untracked: 6+ (all allowed) -> PASS
[2] BYTE-IDENTITY  checked 688 tracked file(s); the only changes are the 3 declared file(s) -> PASS
[3] EOL    checked 9+ text file(s) -> eol: PASS
TREE AUDIT: PASS

# command: git diff 53ca89b --stat
gemma_dataset_harvester.py    | 534 +++++++++++++++++++++++++++++++++++++++++++-
tests/test_remediation_r15.py |   5 +-
tests/test_remediation_r8.py  |   8 +-
3 files changed, 541 insertions(+), 6 deletions(-)
```

Additional QAQC-owned runs (full logs in `C:\Users\jmc53\AppData\Local\Temp\opencode\handoff1-qa\`):

```
qa_e3_probe.py on dirty tree  -> exit 0 (rc_a=0)
qa_e3_probe.py on wt-base@53ca89b -> exit 0 (rc_a=0)
qa_e3_diff.py snap-base vs snap-tree -> exit 0:
  BASE expand seq: [[cardData,gated,lastModified,sha] x3]
  TREE expand seq: [[cardData,gated,lastModified,sha,tags] x3]   # exactly +["tags"] on every call
  BASE discovery_filtered_present: False ; TREE: False ; summary_keys equal
  IDENTICAL: all fields equal except module_file / expand_tuple / has_discovery_filter_param / api expand +tags
pytest tests/test_discovery_filter.py in wt-base@53ca89b -> 54 failed, 2 passed (exit 1)
qa_live_e4_probe.py (live Hub, HF_TOKEN) -> exit 0, PROBE_OK (JSON evidence: HANDOFF-1_iter1_qa_live_e4_probe.json)
qa_e5_probe.py (offline) -> 16/17 checks ok, exit 1 only because my probe expected the bulleted
  form for a non-mapping root; the code raises a single-line ConfigError there, byte-for-byte the
  same discipline as the pre-existing validate_kaggle_config root check (verified side by side)
```

## 3. Per-criterion table

| Criterion | Verdict | Evidence |
|---|---|---|
| E1 tags restored, fallback unchanged | **MET** | `gemma_dataset_harvester.py:5101` = `("cardData","gated","lastModified","sha","tags")`; diff has NO hunk at `_is_expand_fallback_exception`/`_list_datasets_enriched` fallback logic; fallback tests green; LIVE: expand without `tags` → `tags=None` on all 10 rows, with `tags` → populated |
| E2 pure/total descriptor | **MET** | `_discovery_metadata` (`:6378`); my own fuzz: no-`.tags` double, `None`, `42`, dict, `[]`, `""`, bare string, malformed entries (`5`, `"modality:"`, unknown prefix, exact-dup collapse) — never raises, degrades to empty descriptor as documented; 7 E2 unit tests green |
| E3 filter off by default, byte-identical | **MET** | my own `wt-base` worktree + my own harness: run() end-to-end and direct `harvest_category` snapshots IDENTICAL (rc, candidate ids+order, plans stream order, summary keys+values, manifest, 11 staging files, train/eval views, state-DB rows); `discovery_filtered` ABSENT on both trees; only deltas are the mandated `expand +["tags"]` wire change, the new optional param, and `module_file` |
| E4 semantics incl. keep-on-missing | **MET** | offline matrix via module functions with validated rules (camel shape kept, contradictory-task dropped, rule-without-tasks keeps, min_size ladder shorthand+full names, unknown size kept, exclude_variants families + documented FP class, order/tuple-identity preserved); LIVE Hub: `camel-ai/physics` (modality `[]`, task `text-generation`) KEPT under `modals:["text"]` and `modals+tasks`; `tags=None` object KEPT; `region:us`-only KEPT; `modality:video` DROPPED; live top-10: camel kept, 4 non-text dropped |
| E5 loud pre-work validation | **MET** | bulleted ConfigError naming exact paths verified (`'discovery.physics.modals[1]'`, `'discovery.physics.min_size' is not an HF size bucket`, unknown-category names available list, …); suppression cap: 40 violations → 30 bullets + `(+10 more violations suppressed)`; run()-level: bad file → ConfigError BEFORE lock with zero side artifacts (no out/, state.db, lock); missing file loud RuntimeError; `--revise` + `--discovery-config` loud ValueError; valid config accepted and normalized (`1K`→`1K<n<10K`, case-folded) |
| E6 scope | **MET** | `git diff 53ca89b --name-only` = exactly the 3 expected files; `categories.yaml`/`configs/` untouched; zero diff lines on existing `CONFIG_*_KEYS` registries (grep over the full diff); new test file imports only json/sys/dataclasses/pathlib/typing/pytest/module — no network; `test_discovery_surface_stays_outside_the_r11_registries` green |

## 4. Firsthand checks

1. **E3 byte-identity (independent)** — PASS. Built my own worktree `handoff1-qa/wt-base` @ `53ca89b`, wrote my own harness (`qa_qc/reports/HANDOFF-1_iter1_qa_e3_probe.py`, own catalog incl. no-tags/3d/mmlu/task695/gated/dup candidates). Part A drives `gh.run(["--config"])` end-to-end offline; Part B drives `harvest_category` directly with a spy `DatasetSource` and records discover calls, plans-loop stream order, summary keys, `discovery_filtered` presence, state rows. `qa_e3_diff.py` exit 0: everything equal except `module_file`, `expand_tuple`, the new param, and the api `expand` field, which is exactly base+["tags"] on all 3 rank-source calls. The harness demonstrably exercises discovery→summary (non-zero counters: part B `datasets_checked 7, datasets_harvested 6, datasets_dup_only 1, schema_cache_misses 7`; views populated). Unconfigured summary key set identical; `discovery_filtered` absent on BOTH trees.
2. **E4 keep-on-missing on the LIVE Hub** — PASS. `HANDOFF-1_iter1_qa_live_e4_probe.py` (the one deliberate network probe, HF_TOKEN): pre-fix wire `expand=[cardData,gated,lastModified,sha]` → `tags=None` on all rows (defect reproduced); module's enriched call → tags populated; `camel-ai/physics` live descriptor `{"modality": [], "task_categories": ["text-generation"], …}` → kept under `modals:["text"]` AND `modals:["text"],tasks:["text-generation"]`; a `tags=None` object kept; `panxy1019/…` (only `region:us`) kept; `doanh25032004/video_gen_physics_real_video` (modality:video) dropped; `mteb/cqadupstack-physics` (modality:text, task text-retrieval) kept by modals alone, dropped by modals+tasks (live contradictory-task drop); live top-10 under `modals:["text"]`: 6 kept / 4 dropped, `camel_ai_physics_kept: true`.
3. **Pin diffs contain nothing beyond the exact-value update** — PASS. Read both diffs in full: `tests/test_remediation_r8.py` = one hunk (comment extension + `expand_calls == [("downloads", ("cardData","gated","lastModified","sha","tags"))]`); `tests/test_remediation_r15.py` = one hunk (comment + `call["expand"] == […, "tags"]`). Both remain exact-equality assertions (strictly stronger: 5 properties now required). No skip/xfail/deletion/vacuous rewrite anywhere in those files.
4. **E5 invalid configs** — PASS. 16/17 probe checks green; the one "FAIL" was my probe's wrong expectation (non-mapping root uses the single-line ConfigError, identical in shape to `validate_kaggle_config`'s root check — verified side by side, both `ConfigError`). All schema violations produce one bulleted ConfigError with exact key paths and bounded reprs, capped at 30 + suppression count; run() fails before lock/DB/network with no side artifacts.
5. **New tests fail against pre-fix commit, right reason** — PASS. Copied `tests/test_discovery_filter.py` into my `wt-base` worktree (main tree untouched), ran it: **54 failed, 2 passed**. Failures are `AttributeError: module has no attribute '_discovery_metadata'`, missing `--discovery-config`, 4-property expand pins. The 2 passes are `test_harvest_category_unconfigured_has_no_discovery_filtered_key` (the E3 guard — also asserts `datasets_checked == 2`, non-vacuous) and `test_fallback_typeerror_still_plain_retry` (pins the unchanged fallback contract). Removed the copy afterwards.
6. **No network in the new test suite** — PASS. Imports in `tests/test_discovery_filter.py`: `json, sys, dataclasses, pathlib, typing, pytest, gemma_dataset_harvester` only; the only "requests" matches are docstring prose. 56 items collected.
7. **Registries/configs untouched; p0p1_iter4 fence** — PASS. Diff-name-only = 3 files; grep of the full source diff for `CONFIG_(CATEGORY|TOP_LEVEL|HARVESTER|LOCAL_LLM|KAGGLE_PIN)_KEYS` changes = none; `tests/test_remediation_p0p1_iter4.py` untouched and still CRLF (493 CRLF, 0 lone CR).
8. **No probe-specific special-casing / swallowed exceptions in the new code** — PASS. All dataset-id mentions (`camel-ai/physics`, `joey234/mmlu-*`, `Lots-of-LoRAs/task695_*`) occur only in `#` comments; logic is generic prefix-parsing + slug regexes. The only added `except` clauses are in `_load_discovery_config` and re-raise loudly as RuntimeError; no `pass`/silent `continue` added.

## 5. Scope / byte-identity / EOL / coverage

- Scope: `git status --porcelain` = 3 modified + untracked all within `handoffs/`, `qa_qc/reports/`, `tests/test_discovery_filter.py`. `tree_audit.py` with the auditor-corrected invocation: PASS (scope, byte-identity over 688 tracked files, EOL).
- Byte-identity of untouched files: tree_audit [2] PASS + my `git diff 53ca89b --name-only` (exactly 3 files).
- EOL: my own byte audit — `gemma_dataset_harvester.py`, `tests/test_remediation_r8.py`, `tests/test_remediation_r15.py`, `tests/test_discovery_filter.py`: CR=0, UTF-8 OK; `tests/test_remediation_p0p1_iter4.py`: CRLF intact (untouched).
- Coverage: full suite 990 passed / 1 skipped (baseline 934 + 56 new), exit 0 — matches the coder's claim exactly; pyflakes exit 0 on module + new test file.

## 6. Falsification results

- New tests vs `53ca89b` worktree: 54/56 FAIL for the right reason (missing `_discovery_metadata`/`--discovery-config`/5-property expand), 2 guard tests pass by design (see §4.5). The fix is real, not fixture-shaped: the live Hub probe shows the defect (`tags=None` without the expand entry) and the keep-on-missing behavior on real `DatasetInfo` objects.
- E3 falsification: the unconfigured path on the dirty tree is identical to `53ca89b` except the mandated wire `expand +["tags"]` — confirmed by snapshot diff, not by the coder's harness.

## 7. Failures

None.

## 8. Open flags for the next role

- `min_size` shorthand is resolved only at validation time; a direct caller passing a raw (unvalidated) rule with `min_size: "1K"` to `_candidate_passes_discovery_filter` gets a silent no-op for that key. The contract is "validated rule" (run() and the test helper always normalize first); noted as a sharp edge, not a defect.
- `exclude_variants` false-positive class (`mmlu-*` / `task<digits>_*` non-benchmark slugs, owner-agnostic fullmatch) is documented in the code comment and opt-in per category.
- Descriptor preserves tag-value case (`Text` vs `text` both kept; dedup is exact-value); matching lowercases both sides, so filtering is case-insensitive — cosmetic only.
- Live fallback against a Hub that rejects the `tags` expand option remains asserted-from-unchanged-code (no diff hunk in the fallback path; fallback tests green; no such Hub available to probe).

## 9. === HANDOFF RETURN === block

```
=== HANDOFF RETURN ===
TASK: HANDOFF-1 — HF discovery metadata + opt-in filter
ROLE: QAQC
ITERATION: 1
MODE: A (repo access)
BASE_COMMIT: 53ca89b
HEAD_AT_RETURN: 53ca89b778ad4c197bf47378d6e0fe4df20ddcba
TREE_AT_RETURN: 3 modified, 13 untracked (all within handoffs/, qa_qc/reports/, tests/test_discovery_filter.py)
REPORT_PATH: qa_qc/reports/HANDOFF-1_iter1_qa.md
BATTERY:
  pytest:           PASS 990 passed, 1 skipped (exit 0, 110.41s)
  pyflakes:         PASS exit 0 (gemma_dataset_harvester.py + tests/test_discovery_filter.py)
  probes-sentinel:  PASS exit 0 (0/13 confirmed)
  help:             PASS exit 0 (--discovery-config PATH listed)
  scope:            CLEAN (tree_audit PASS with auditor-corrected expect set; git diff --stat = exactly 3 files)
  byte-identity:    CLEAN (tree_audit byte-identity PASS over 688 tracked files; independent worktree E3 snapshot diff IDENTICAL except mandated expand +["tags"])
  eol:              CLEAN (CR=0 on all LF files; test_remediation_p0p1_iter4.py CRLF intact and untouched)
CRITERIA:
  E1 "tags restored, fallback unchanged"  MET — :5101 tuple gains "tags"; no diff hunk in fallback path; fallback tests green; live: expand without tags -> tags=None on all rows, with tags -> populated
  E2 "pure/total descriptor"  MET — _discovery_metadata :6378; own fuzz over hostile shapes never raises; 7 E2 tests green
  E3 "filter off by default, byte-identical"  MET — own wt-base@53ca89b + own harness: run() e2e and direct harvest_category snapshots identical (ids/order/counters/manifest/staging/views/state rows); discovery_filtered ABSENT on both trees
  E4 "filter semantics incl. keep-on-missing"  MET — offline matrix via module functions + LIVE Hub: camel-ai/physics (no modality, task text-generation) KEPT under modals:["text"] and modals+tasks; tags=None object KEPT; modality:video DROPPED; live top-10 camel kept
  E5 "config validated loudly pre-work"  MET — bulleted ConfigError with exact key paths; cap 30 + suppression count; run() fails before lock with zero side artifacts; missing file and --revise combos loud; valid config normalized
  E6 "scope"  MET — exactly 3 modified files; categories.yaml/configs/ untouched; no existing CONFIG_*_KEYS changed; new tests offline (56 items, no network imports)
FIRSTHAND:
  - E3 worktree byte-identity (own worktree+harness)  PASS — snapshot diff exit 0, only expand +tags / module_file / new param differ
  - E4 live keep-on-missing (HF_TOKEN, real Hub)  PASS — camel-ai/physics kept under modals:["text"]; tags=None object kept; probe JSON saved
  - r8/r15 pin diffs = exact-value-only  PASS — one hunk per file, exact-equality assertions, strictly stronger
  - E5 invalid-config battery  PASS — 16/17 probe checks (17th is the root-not-mapping single-line ConfigError, same discipline as validate_kaggle_config)
  - new tests vs pre-fix 53ca89b worktree  PASS — 54/56 fail (no _discovery_metadata / no flag / 4-tuple pin); 2 passing are non-vacuous guards
  - no network added to tests  PASS — import + content scan
  - registries/configs/p0p1_iter4 untouched  PASS — diff name-only, diff grep, CRLF byte count
DISPOSITIONS:
  - r8/r15 pin updates  ACCEPT — independently read both diffs in full: each is exactly the expected expand tuple/list gaining "tags" plus comment; nothing loosened; consistent with the auditor ruling
FAILURES:
  (none)
FLAGS_FOR_AUDITOR:
  - min_size shorthand resolves only at validation; raw unvalidated rules passed directly to the filter no-op on that key (contract: validated rules)
  - exclude_variants FP class documented in code; opt-in per category
  - live fallback vs a hub rejecting expand=tags remains asserted from unchanged code + green fallback tests
UNVERIFIED:
  - live hub that rejects the "tags" expand option (none available); covered by unchanged fallback path + tests
VERDICT: PASS
=== END RETURN ===
```
