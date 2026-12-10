# CODER notes — HANDOFF-1 (HF discovery metadata + opt-in filter), iteration 1

Role: CODER. Base: `53ca89b`, branch `codex/kaggle-source-plan`.
Report written incrementally; final verdict in the `=== HANDOFF RETURN ===` block.

## 0. Pre-flight readings

- Handoff read in full: `handoffs/HANDOFF-1_coder_handoff.md` (§2 objective,
  §2.3 E1–E6, §3 seams, §5 battery, §7 return contract, §8 fences).
- Proposal read in full: `handoffs/HANDOFF-1_hf_discovery_metadata_proposal.md`
  (incl. §4 limitations: missing metadata != bad; size is a heuristic).
- Code seams read at base: `_LICENSE_EXPAND_PROPERTIES` (5095),
  `_is_expand_fallback_exception` (5185), `_list_datasets_enriched` (5217),
  `fetch_top_datasets` (5369), `harvest_category` (6824), candidate loop
  (7190), `validate_kaggle_config` (6122), `--kaggle-config` wiring (11164 /
  11365 / 11493), r11 registry pins (`tests/test_remediation_r11.py:1084-1088`).

## 1. Design decisions

- **E1**: `"tags"` appended to `_LICENSE_EXPAND_PROPERTIES`
  (`gemma_dataset_harvester.py:5101`); the contract fallback
  (`_is_expand_fallback_exception` → plain call) is untouched.
- **E2**: `_discovery_metadata(ds_info)` (`:6378`) — pure/total descriptor
  `{modality, task_categories, size_categories, language, format, has_tags}`;
  tolerates `tags=None`, non-list tags, malformed entries, doubles with no
  `.tags`. Never raises; no network/IO. Duplicate tag values collapse.
- **E4**: `_candidate_passes_discovery_filter` (`:6472`) +
  `_apply_discovery_filter` (`:6525`, order- and tuple-identity-preserving).
  Keep-on-missing-metadata per check; the `modals` check cross-checks
  present-but-contradicted task metadata exactly as the handoff's
  `camel-ai/physics` example requires (verified against the REAL hub object:
  descriptor `{"modality": [], "task_categories": ["text-generation"], ...}`
  survives `modals: ["text"], tasks: ["text-generation"]`).
- **E5**: `validate_discovery_config` (`:6556`) / `_load_discovery_config`
  (`:6693`) — the `validate_kaggle_config` bounded-error discipline verbatim
  (exact key paths, `_bounded_repr` values, `_CONFIG_ERROR_MAX_ITEMS` cap +
  suppression count, one bulleted `ConfigError`); `--discovery-config PATH`
  wired in `run()` next to `--kaggle-config` (harvest-mode only, loud pre-work
  failures). NO key added to any `CONFIG_*_KEYS` registry;
  `categories.yaml`/`configs/` untouched.
- **E3**: the filter is applied in `harvest_category` (`:7544`) AFTER
  discovery + the all-sources-failed loud abort and BEFORE the plans loop
  (a dropped candidate spends no state-DB write, no stream, no LLM call);
  `summary["discovery_filtered"]` is added ONLY when a rule is active for the
  category — the same conditional-summary-key shape the module already uses
  for `discovery_empty` — so an unconfigured run keeps the exact pre-`53ca89b`
  summary key set and byte-identical outputs (§5 below).
- **exclude_variants rule (precise, testable)** — `_is_benchmark_variant_id`
  (`:6456`), owner-agnostic on the slug (id after the last '/'):
  1. `mmlu(?:[-_].*)?` (case-insensitive, fullmatch): slug is `mmlu` or
     starts `mmlu-`/`mmlu_` — every MMLU re-publication incl. `cais/mmlu`.
  2. `task\d+(?:[-_].*)?` (case-insensitive, fullmatch): the numbered
     Lots-of-LoRAs prompt-permutation family (`task695_...`).
  Documented false-positive risk: a non-benchmark slug starting `mmlu-`
  (e.g. `acme/mmlu-annotations`) or `task<digits>_` (e.g.
  `acme/task42_checklist`) is dropped too; both shapes are dominated by
  benchmark permutations in practice, and the check only runs where an
  operator set `exclude_variants: true`. Live 18-candidate `electrical` set:
  8 dropped, ALL 8 variant-family, 0 false positives.
- **run() call sites** (`:12011`): the optional `source=` / `discovery_filter=`
  kwargs are passed ONLY when they have an effect — a category with no pin
  list and no discovery rule takes the EXACT pre-HANDOFF-1 call shape, so the
  suite's injected `harvest_category` doubles (5-positional-arg signature,
  `tests/test_remediation_r9.py:321` / `test_remediation_r14.py:485`) keep
  working unchanged (this mirrors the KAGGLE-2 "no source argument at all"
  precedent; passing `discovery_filter=None` unconditionally broke 4 r9/r14
  tests mid-iteration and was restructured).

## 2. DEVIATION (declared, adjudication requested)

E1 (add `"tags"` to the expand tuple) collides with two existing exact-value
pins of that tuple:

- `tests/test_remediation_r8.py:513` —
  `assert api.expand_calls == [("downloads", ("cardData", "gated", "lastModified", "sha"))]`
- `tests/test_remediation_r15.py:682` —
  `assert call["expand"] == ["cardData", "gated", "lastModified", "sha"]`

The handoff is internally inconsistent here: §2.2.1/E1 mandate the tuple
change, while §4 says "byte-identical: ... all existing tests", and §5
demands `0 failed`. I resolved in favour of the mandated contract change
(E1) and updated ONLY the two pinned expected values — no assertion was
weakened (each pin still requires cardData + gated + lastModified + sha, now
plus tags, i.e. both pins are strictly STRONGER than before; the fallback
tests around them are untouched and pass). Consequence:
`qa_qc/tree_audit.py` reports `FAIL scope` on exactly those two files
(§4 below). Reverting the pin updates would re-red the battery; the
auditor must either accept the pins or re-scope E1.

## 3. Implementation log

- `gemma_dataset_harvester.py`:
  - `:5093-5101` — comment + `_LICENSE_EXPAND_PROPERTIES` gains `"tags"` (E1).
  - `:6282-6722` — new HANDOFF-1 section: size-bucket ladder
    (`_HF_SIZE_BUCKETS`/`_HF_SIZE_BUCKET_RANK`/`_HF_SIZE_FLOOR_ALIASES`),
    `_DISCOVERY_TAG_PREFIXES`, `_discovery_metadata`, the variant regexes +
    `_is_benchmark_variant_id`, `_candidate_passes_discovery_filter`,
    `_apply_discovery_filter`, `_resolve_min_size_bucket`,
    `validate_discovery_config`, `_load_discovery_config`
    (`DISCOVERY_CONFIG_TOP_KEY = "discovery"`, `CONFIG_DISCOVERY_KEYS`).
  - `:7277` — `harvest_category(..., discovery_filter=None)` param.
  - `:7544-7561` — the opt-in filter block (counter + INFO line).
  - `:7586-7591` — zero-candidates message names the filter's drop count
    (only reachable with a rule active).
  - `:11656-11669` — `--discovery-config PATH` argparse flag.
  - `:11880-11893` — run() pre-work load/validate + `--revise` rejection.
  - `:12006-12032` — per-category rule threading (kwargs only when effective).
- `tests/test_remediation_r8.py:513` — pin updated (DEVIATION, §2).
- `tests/test_remediation_r15.py:682` — pin updated (DEVIATION, §2).
- `tests/test_discovery_filter.py` — NEW: 56 test items, all offline.

## 4. Battery results (verbatim)

| Check | Result |
|---|---|
| `python -m pytest tests -q` | **PASS — 990 passed, 1 skipped, 0 failed** (baseline 934 + 56 new) in 97.09s |
| `python -m pyflakes gemma_dataset_harvester.py tests/test_discovery_filter.py` | **PASS — exit 0** (0 findings) |
| `python gemma_dataset_harvester.py --help` | **PASS — exit 0**; output lists `--discovery-config PATH` + the HANDOFF-1 help text |
| `python qa_qc/probe_findings.py --expect-fixed` | **PASS — exit 0**; `PROBES COMPLETE: 0/13 suspected defects confirmed.` / `SENTINEL: all probes fixed (0 confirmed) - exit 0` |
| `python qa_qc/tree_audit.py --expect "gemma_dataset_harvester.py" --allow-untracked "tests/test_discovery_filter.py,handoffs/,qa_qc/reports/"` | **FAIL scope/byte-identity** — `UNEXPECTED tests/test_remediation_r15.py`, `UNEXPECTED tests/test_remediation_r8.py` (exactly the two declared §2 files; `untracked: PASS`; `eol: PASS`). Nothing outside the declared deviation drifted. |

EOL audit (explicit): `gemma_dataset_harvester.py`,
`tests/test_discovery_filter.py`, `tests/test_remediation_r8.py`,
`tests/test_remediation_r15.py`, `qa_qc/reports/HANDOFF-1_coder_notes.md`
— CR count 0 and UTF-8-decodable for all five.

Git state at return: `M gemma_dataset_harvester.py`,
`M tests/test_remediation_r15.py`, `M tests/test_remediation_r8.py`;
untracked: the two handoff docs (pre-existing), the report, the new test
file. No commit/stash performed; HEAD remains `53ca89b778ad4c197bf47378d6e0fe4df20ddcba`.

## 5. E3 byte-identity proof (worktree diff)

Method: `git worktree add <Temp>\opencode\handoff1-baseline 53ca89b`
(detached, clean), then ONE scratch harness
(`<Temp>\opencode\handoff1-e3\probe_e3.py`, outside the repo) executed
against both trees. The harness drives `gh.run([...])` end-to-end OFFLINE
(fake `_FakeApi` with the handoff's measured defect catalog — 3d/video
datasets, MMLU/Lots-of-LoRAs variants, gated, camel-ai-shaped; stubbed
`hf_load_dataset` + `ask_gemma_schema_map`; temp output_dir/state_db; no
discovery config) and dumps a canonical JSON snapshot of every
order/count-sensitive observable: rc, the per-rank-source `list_datasets`
id sequence, the full category summary, the manifest datasets, staging
file names, train-view source order, and the state-DB rows (volatile
timestamp keys stripped).

Result: **IDENTICAL** (the only textual difference is the snapshot's
`module_file` field, which necessarily names the respective tree root).
Observed values on BOTH trees:

- `list_calls_id_order` (all three rank sources, same order):
  `home3d2001/OpenUsd_Physics_Showcase, Anates-Labs-Research/Physics-IQ-Verified,
  khoavucao2511/ambench-cabinet-pick-place-lab, camel-ai/physics,
  joey234/mmlu-physics-neg, Lots-of-LoRAs/task695_physics_easy,
  org/good-physics-corpus, org/gated-ds`
- counters: `datasets_checked 7, datasets_harvested 6, datasets_dup_only 1,
  duplicates_skipped 1, train_rows 4, eval_rows 2, license_blocked 0,
  schema_cache_misses 7, discovery_errors []` — and NO
  `discovery_filtered` key (the unconfigured summary key set is exactly
  the pre-HANDOFF-1 set).
- staging files (6 names), train-view order (4 ids), state rows, `rc 0` —
  all equal.

Caveat stated honestly: the HTTP request kwarg (`expand=[...,'tags']`) IS
part of the mandated E1 change and therefore differs on the wire; §2.2.5/E3
pin candidate set/order/counters/outputs, which are identical — the audit's
byte-identity section confirms no content identity change outside the two
declared test files.

## 6. Optional live evidence (NOT a test; read-only, HF_TOKEN in env)

- Defect reproduced live on `electrical`, same query,
  `sort=downloads limit=8`: `expand=['cardData']` → `tags: []` for all 8;
  `expand=['cardData','tags']` → tags populated
  (`modality:text`, `size_categories:n<1K`, `language:en`, ...).
- The module's own filter on the real 18-candidate downloads list:
  - `exclude_variants: true` → 10 kept / 8 dropped, ALL 8 variant-family
    (`Lots-of-LoRAs/task695_mmmlu_answer_generation_electrical_engineering`
    + 7 `joey234/mmlu-electrical_engineering*` permutations), 0 false
    positives in this set.
  - `modals: ["text"]` alone → 17 kept / 1 dropped
    (`Beifengdo/Marine-Electrical-and-Electronic-Engineering`,
    modality video+document) — the MMLU variants are text and survive,
    which is exactly why `exclude_variants` exists.
  - combined `modals+min_size:1K+exclude_variants` → 7 kept / 11 dropped
    (8 variant-family + the video one + 2 n<1K corpora).
- `camel-ai/physics` real `DatasetInfo` → descriptor
  `{"modality": [], "task_categories": ["text-generation"], "language": ["en"],
  "has_tags": true}`; survives `modals:["text"], tasks:["text-generation"]`
  (the keep-on-missing rule against the REAL hub object).

## 7. Unverified / notes

- The `min_size` floor is a heuristic and drops small LEGITIMATE corpora
  when configured (live evidence: `cristiano-sartori/electrical_engineering`,
  `team-sbai/kknd-3-Electrical_Engineering_Exam`, both n<1K, dropped by the
  combined rule) — the proposal §4 documented trade-off; opt-in per category.
- A category whose rule filters EVERYTHING surfaces the module's
  zero-candidates WARNING + `discovery_empty` flag, with the drop count
  appended to the message (gemma_dataset_harvester.py:7586).
- The baseline worktree and scratch harness under
  `C:\Users\jmc53\AppData\Local\Temp\opencode\` are left in place for QAQC
  reproduction (`git worktree list` shows `handoff1-baseline`); remove with
  `git worktree remove` after adjudication.

=== HANDOFF RETURN ===
TASK: HANDOFF-1 — HF discovery metadata + opt-in filter
ROLE: CODER
ITERATION: 1
MODE: A (repo access)
BASE_COMMIT: 53ca89b
HEAD_AT_RETURN: 53ca89b778ad4c197bf47378d6e0fe4df20ddcba
TREE_AT_RETURN: 3 modified, 4 untracked (2 pre-existing handoff docs + report + new test file)
REPORT_PATH: qa_qc/reports/HANDOFF-1_coder_notes.md
BATTERY:
  pytest:           PASS 990 passed, 1 skipped | FAIL none (934 baseline + 56 new, 0 failed)
  pyflakes:         PASS exit 0 | FAIL none
  probes-sentinel:  PASS exit 0 | FAIL none (0/13 confirmed)
  help:             PASS (--discovery-config PATH listed, exit 0) | FAIL none
  scope:            DRIFT tests/test_remediation_r8.py, tests/test_remediation_r15.py — the two DECLARED pin updates of §2 (tree_audit FAIL scope on exactly those; untracked PASS; nothing else drifted)
  byte-identity:    CLEAN (worktree diff 53ca89b vs tree: candidate ids/order/counters/staging/train-order/state-rows IDENTICAL; unconfigured summary key set unchanged)
  eol:              CLEAN (CR=0, UTF-8 on all 5 touched files)
CRITERIA:
  E1 "tags restored"             MET — gemma_dataset_harvester.py:5101 includes "tags"; tests/test_discovery_filter.py::test_expand_properties_include_tags + ::test_enriched_call_passes_tags_to_the_double + ::test_fallback_typeerror_still_plain_retry / ::test_fallback_duck_typed_http400_still_plain_retry (fallback unchanged, green); live probe: expand=['cardData','tags'] → tags populated
  E2 "descriptor helper"         MET — gemma_dataset_harvester.py:6378 _discovery_metadata; tests/test_discovery_filter.py E2 block (7 tests: full tags, tags=None, no .tags attribute, empty/non-list, malformed entries, bare string, hostile-shape never-raises fuzz); real DatasetInfo descriptor recorded in §6
  E3 "filter off by default"     MET — §5 worktree diff IDENTICAL (ids/order/counters/staging/train-order/state-rows, rc 0); summary key set unchanged (test_harvest_category_unconfigured_has_no_discovery_filtered_key)
  E4 "filter semantics"          MET — gemma_dataset_harvester.py:6472/:6525; tests/test_discovery_filter.py E4 block incl. camel-ai/physics keep (test_modals_keeps_missing_modality_with_matching_task), no-tags-at-all keep, contradictory-task drop, min_size ladder, exclude_variants families; discovery_filtered counted (test_harvest_category_counts_discovery_filtered); live electrical probe: 8/18 dropped, all 8 variant-family
  E5 "config validated loudly"   MET — gemma_dataset_harvester.py:6556/:6693, --discovery-config at :11656/:11880; tests/test_discovery_filter.py E5 block (documented shape accepted; 18 parametrized bounded rejections with exact key paths; suppression cap; unknown-category; missing file/invalid YAML loud pre-work failures; --revise rejection; run()-level e2e)
  E6 "scope"                     MET WITH DECLARED DEVIATION — gemma_dataset_harvester.py + new tests/test_discovery_filter.py + report; categories.yaml/configs/CONFIG_*_KEYS untouched (test_discovery_surface_stays_outside_the_r11_registries); the ONLY extra edits are the two expand-tuple pins in r8/r15 forced by E1 (§2) — auditor adjudication requested
FILES_CHANGED:
  - gemma_dataset_harvester.py — expand tuple +tags; new HANDOFF-1 section (descriptor/variant/filter/config-validation/loaders); harvest_category discovery_filter param + filter block + counter + zero-msg clause; --discovery-config flag + run() wiring (kwargs only when effective)
  - tests/test_remediation_r8.py — line 513 pin updated to the mandated 5-property expand tuple (DEVIATION §2)
  - tests/test_remediation_r15.py — line 682 pin updated to the mandated 5-property expand list (DEVIATION §2)
  - tests/test_discovery_filter.py — NEW, 56 test items, offline
  - qa_qc/reports/HANDOFF-1_coder_notes.md — this report
TESTS_ADDED: 56  # tests/test_discovery_filter.py (E1: 5, E2: 7, E4: 13, E5: 29, E6: 1, plus the two pin guards live in r8/r15)
APPROACH:
  Restored tags via the expand tuple (fallback untouched), then built a pure/total descriptor helper and an opt-in filter applied in harvest_category between discovery and the plans loop so dropped candidates spend no DB/stream/LLM work and are counted in discovery_filtered (a conditional summary key, so unconfigured runs keep the exact pre-53ca89b key set). The filter config follows the --kaggle-config precedent exactly: separate YAML file, validate_kaggle_config's bounded-error discipline, harvest-mode-only flag, loud pre-work failures, no CONFIG_*_KEYS change. Keep-on-missing-metadata is per-check (unknown != bad), with modals cross-checking contradictory task metadata exactly as the handoff's camel-ai/physics example defines. Byte-identity was proven with a worktree at 53ca89b driven through the same offline run() harness.
DEVIATIONS:
  - tests/test_remediation_r8.py:513 and tests/test_remediation_r15.py:682 — the handoff mandates adding "tags" to _LICENSE_EXPAND_PROPERTIES (E1) while also pinning those two files byte-identical (§4); the pins' expected values were updated (strictly stronger: 5 properties required instead of 4); tree_audit consequently FAILs scope on exactly those two files. Adjudication requested: accept the pins (then re-run tree_audit with the two paths allowed) or re-scope E1.
RISKS_FOR_AUDITOR:
  - exclude_variants rule: owner-agnostic slug regexes (mmlu(?:[-_].*)? / task\d+(?:[-_].*)?, case-insensitive, fullmatch); documented false-positive classes mmlu-*/task<digits>_* non-benchmark slugs; live 18-candidate electrical set showed 8/8 dropped correctly, 0 false positives; cais/mmlu itself is dropped when enabled.
  - min_size: HF bucket ladder ordering with lower-bound shorthands (1K == 1K<n<10K, 1T == n>1T); drops small legitimate corpora when configured (live: 2 n<1K corpora dropped) — proposal §4 trade-off, opt-in.
  - missing-metadata policy: kept everywhere (unknown != bad); the only drop path from missing modality is a PRESENT contradicting task against a rule that HAS tasks (handoff §2.2.4 wording); a rule without tasks never drops on missing modality.
  - discovery_filtered is a conditional summary key (present only when a rule is active) to preserve byte-identity of unconfigured summaries — same shape as the existing discovery_empty flag.
UNVERIFIED:
  - Live-hub behaviour of the FALLBACK with a hub that rejects the tags option — ASSERTED from the unchanged fallback code + green fallback tests (no live hub that rejects expand was available; the TypeError and duck-typed-400 doubles cover the contract).
  - The 2026-11-29/2026-12-08 smokes re-run — ASSERTED byte-identical via the worktree diff harness (the smokes themselves were not re-executed; no harvested_datasets/ or state snapshot was touched per the fences).
VERDICT: NEEDS-DECISION
  (all six criteria implemented and green; the single open item is the declared
  r8/r15 pin-update deviation in §2/§DEVIATIONS, which only the auditor can
  rule on; every other battery check is PASS and the tree is left dirty.)
=== END RETURN ===
