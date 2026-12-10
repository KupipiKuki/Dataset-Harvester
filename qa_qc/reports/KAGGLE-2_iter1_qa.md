# KAGGLE-2 iteration 1 — QAQC report

## 1. Header

| Field | Value |
|---|---|
| Task | KAGGLE-2 — Pinned Kaggle reads (second DatasetSource) |
| Role | QAQC (Mistral Large 4; independent of coder GLM-5.3-Flash) |
| Mode | A (repo access + shell) |
| Base commit | `203c030` |
| HEAD at return | `203c030bdece6bbab7677b1e03b1cf2caf1f2d48` (unchanged; no commit/stash/checkout) |
| Date | 2026-12-07 |
| Tree state | DIRTY by design: 3 modified (`gemma_dataset_harvester.py`, `pyproject.toml`, `tests/test_kaggle_source.py`), 1 staged-new (`tests/test_kaggle_source_reads.py`), untracked under `handoffs/` + `qa_qc/reports/` (incl. this report and my probe scripts) |
| Inputs | `handoffs/KAGGLE-2_qaqc_handoff.md`, coder return (`qa_qc/reports/KAGGLE-2_coder_notes.md`), auditor report (`qa_qc/reports/KAGGLE-2_iter1_audit.md`), the diff |

## 2. Commands run + trimmed output (one block per command)

```powershell
python -m pytest tests -q
# -> "907 passed, 1 skipped in 140.79s (0:02:20)" | PYTEST_EXIT=0
#    (raw log: C:\Users\jmc53\AppData\Local\Temp\opencode\k2_qa_pytest.txt)

python -m pyflakes gemma_dataset_harvester.py tests/test_kaggle_source.py tests/test_kaggle_source_reads.py
# -> (no output) | exit 0 ; module alone also exit 0

python gemma_dataset_harvester.py --help
# -> HELP_EXIT=0; "[--kaggle-config PATH]" at usage line 22 and
#    "--kaggle-config PATH  KAGGLE-2: path to a pinned-Kaggle config file (YAML)" line 185

python qa_qc/probe_findings.py --expect-fixed
# -> "PROBES COMPLETE: 0/13 suspected defects confirmed."
#    "SENTINEL: all probes fixed (0 confirmed) - exit 0" | PROBES_EXIT=0

python qa_qc/tree_audit.py --expect "gemma_dataset_harvester.py,pyproject.toml,tests/test_kaggle_source.py,tests/test_kaggle_source_reads.py" --allow-untracked "handoffs/,qa_qc/reports/"
# -> scope: PASS (4 tracked modified, untracked all allowed)
#    byte-identity: PASS ("checked 639 tracked file(s); the only changes are the 4 declared file(s)")
#    eol: PASS (19 text files, CR=0) | TREE_EXIT=0

git diff 203c030 --stat
# -> gemma_dataset_harvester.py | 752 ++++...-
#    pyproject.toml | 12 +     tests/test_kaggle_source.py | 71 +-   tests/test_kaggle_source_reads.py | 1212 ++++
#    4 files changed, 2043 insertions(+), 4 deletions(-)

git diff 203c030 --stat -- tests/
# -> only tests/test_kaggle_source.py and tests/test_kaggle_source_reads.py (B8 scope)

python qa_qc/reports/KAGGLE-2_iter1_qa_firsthand.py   # my own 11-check firsthand probe
# -> TOTAL=11 FAIL=0 | exit 0 (full output in section 4)

# Non-vacuity, scratch copies under C:\Users\jmc53\AppData\Local\Temp\opencode\ (real tree untouched):
python -m pytest tests/test_kaggle_source_reads.py tests/test_kaggle_source.py -q   # in k2_mut_a
# -> "4 failed, 65 passed" | exit 1
#    FAILED test_pin_report_stays_false_when_revision_contradicts_the_pin
#    FAILED test_unknown_dataset_id_fails_loud_and_unpinned
#    FAILED test_missing_kagglehub_raises_clear_error_and_pipeline_statuses_it
#    FAILED test_module_imports_and_kaggle_source_fails_clearly_without_kagglehub
python -m pytest tests/test_kaggle_source_reads.py tests/test_kaggle_source.py -q   # in k2_mut_b
# -> "16 failed, 53 passed" | exit 1 (incl. test_hf_and_kaggle_ids_sharing_a_string_do_not_collide,
#    test_pinned_csv/jsonl/parquet_rows_flow_through_the_pipeline, test_export_gate_blocks_...)

python -m pytest tests/test_kaggle_source_reads.py -q   # in the REAL tree
# -> "50 passed in 6.82s"  (coder's TESTS_ADDED: 50 confirmed at item level)
```

## 3. Per-criterion table

| Criterion | Verdict | Evidence (all reproduced firsthand, not trusted from the coder) |
|---|---|---|
| B1 pinned read works (fixture) | MET | My probe ran `harvest_category(..., source=KaggleSource([pin v3 data.csv], downloader=fake))`: `datasets_harvested=1`, 2 records in train.jsonl, state row `kaggle:acme/code-pins` HARVESTED, download call exactly `('acme/code-pins/versions/3','data.csv')` — the versioned handle + dataset-relative file are the configured pin (`gh:6021`). `discover` returns exactly the pins, ignores `search_query`/`top_k` (`gh:6044-6066`) — no catalog search. Suite tests (csv/jsonl/parquet/run-level) pass. |
| B2 truthful pin evidence + export gate | MET | `open_stream` writes `pin_report["pinned"]=False` first, `True` only after the pinned version+file were opened (`gh:6088-6104`). My probe: exact pin -> `pinned=True` + extras; `revision="999"` -> `KaggleSourceError("...mismatch...")`, `pinned=False`, zero downloads; unknown id -> raises, `pinned=False`. Export gate at `gh:8822-8826` requires `revision_pinned_preview is True and revision_pinned_bulk is True`; my probe: real Kaggle sidecar -> `_validate_staging_provenance` = `None`, tampered `revision_pinned_bulk=False` -> `"REVISION_UNPINNED"`; full `build_export_gate_report` on the pinned harvest -> contributor verdict `ALLOWED / POLICY_RESOLVED`. Gate still blocks unpinned Kaggle provenance. |
| B3 provenance additive, HF byte-identical | MET | My probe harvested Kaggle + HF in the same tree and parsed the base-`203c030` module AST for the pre-KAGGLE-2 payload keys (16 incl. `staging_sha256`). Kaggle sidecar keys = those 16 + exactly `{provider, source_version, source_file, source_checksum, source_url, declared_license}`; values correct (`provider="kaggle"`, `source_version=3`, checksum == sha256 of the cached pinned file, `declared_license="CC0-1.0"`; `None` recorded when absent per the license-absence test). HF sidecar key set == the base 16, no provider/source_* keys. `schema == provenance.v2` unbumped (`gh:3231-3241` writes the additive block only when `provider not in (None, HF_PROVIDER)`). |
| B4 provider-qualified identity | MET | My probe: `qualified_dataset_key` raises `ValueError` for `""`, `":"`, `"a:b"`, `None`, `5` (`gh:5653-5656`); `qualified_dataset_key("huggingface", id)` returns the raw id unchanged; the Kaggle harvest's state row is keyed `kaggle:acme/code-pins` while the raw string is absent from that state — no collision, HF stays raw. `KaggleDatasetInfo.id = qualified_dataset_key(KAGGLE_PROVIDER, handle)` (`gh:5868`). |
| B5 optional dependency | MET | With MY OWN `sys.meta_path` blocker (find_spec raising ImportError for `kaggle`/`kagglehub`) in a subprocess: module imports (`MODULE_IMPORTS_WITH_BLOCKER=1`), `_kagglehub_module()` returns `None` (guarded `try/except ImportError` inside the function, `gh:5742-5746` — no top-level kaggle import), `open_stream` raises `KaggleSourceError` naming kagglehub with `pinned=False`, and a full `harvest_category` records `LOAD_ERROR` (attempts=1, bounded error_detail) — a STATUS, not a crash. |
| B6 failures surfaced, no new status | MET | My probe: downloader raising `RuntimeError("401 Client Error: Unauthorized")` -> state row `LOAD_ERROR`, `attempts=1`, `next_eligible_at` set (+6h backoff), `error_detail` bounded. `KaggleSourceError(RuntimeError)` and `RuntimeError` is in `EXPECTED_STREAM_ERROR_TYPES` (`gh:6452-6457`). Status taxonomy AST-compared against base `203c030`: identical; `_KNOWN_STATUS_CODES` still 11 — no 12th status. |
| B7 bounded cache | MET | My probe with a counting downloader and shared `cache_dir`: two `KaggleSource` instances opening pin v3 -> exactly 1 download call (`.../versions/3`); pin v4 -> a second call (`.../versions/4`), v3 cache file bytes intact, v4 rows streamed from the v4 file. Cache key `<owner>__<slug>/v<version>/<file>` (`gh:5998-6004`); atomic copy via tmp+fsync+`os.replace` (`gh:6029-6041`). |
| B8 no regression / no scope creep | MET | Full suite 907 passed / 1 skipped / 0 failed (exit 0); pyflakes exit 0; `git diff 203c030 -- tests/` touches only the two kaggle test files; the module diff is 8 hunks, all in the declared regions (header docs, `_write_staging_provenance` additive kwargs, the KAGGLE-2 block after `qualified_dataset_key`, additive kwargs at the one `_write_staging_provenance` call site, `run()` x3). `harvest_category` signature is byte-identical to base (already had `source=` from KAGGLE-1; `source is None` -> `HuggingFaceSource`, `gh:6817-6818`). `run()` calls `harvest_category(cat, categories[cat], global_cfg, api, state_db)` with NO `source=` for unpinned categories (`gh:11354-11357`) — HF default path unchanged, frozen doubles safe. No live network in tests (all kagglehub access via injected fakes / blocker). |

## 4. Firsthand checks (my own probe: `qa_qc/reports/KAGGLE-2_iter1_qa_firsthand.py`, 11/11 PASS, exit 0)

- B1 pinned read: PASS — `harvested=1 records=2 status=HARVESTED state_id='kaggle:acme/code-pins' download_calls=[('acme/code-pins/versions/3', 'data.csv')]`
- B2 pin True on exact pin: PASS — `report={'pinned': True, 'source_version': 3, 'source_file': 'data.csv', 'source_url': '.../acme/code-pins/versions/3'} rows=1 split=train config=None`
- B2 contradicted revision raises: PASS — `KaggleSourceError("pinned kaggle acquisition mismatch...") pinned=False extra_calls=[]`
- B2 unknown id raises unpinned: PASS — `pinned=False`
- B2 export gate: PASS — real sidecar verdict `None`; `revision_pinned_bulk=False` verdict `'REVISION_UNPINNED'`; full gate contributor `{"dataset_id": "kaggle:acme/code-pins", "verdict": "ALLOWED", "reason": "POLICY_RESOLVED"}`
- B3 kaggle sidecar +6 additive, schema unbumped: PASS — `extra=['declared_license','provider','source_checksum','source_file','source_url','source_version'] schema=provenance.v2`
- B3 HF sidecar key set == base-203c030 payload: PASS — `hf_keys` (16) == base payload keys, `harvested=1`
- B4 qualified_dataset_key: PASS — `raises=[('', 'ValueError'), (':', 'ValueError'), ('a:b', 'ValueError'), (None, 'ValueError'), (5, 'ValueError')] hf_passthrough='acme/code-pins' raw_id_in_kaggle_state=False`
- B6 auth failure: PASS — `status='LOAD_ERROR' attempts=1 next_eligible_at=2026-12-07T12:03:17... error_detail='401 Client Error: Unauthorized' taxonomy_same=True n_statuses=11`
- B7 cache: PASS — `calls=[('.../versions/3', 'data.csv'), ('.../versions/4', 'data.csv')] pinned_v3=True pinned_v4=True v3_file_intact=True`
- B5 own meta_path blocker (subprocess, rc=0): PASS — `MODULE_IMPORTS_WITH_BLOCKER=1`, `kagglehub_module_returns: None`, `OPEN_STREAM_RAISED=KaggleSourceError pinned=False msg="the optional 'kagglehub' package is required..."`, `PIPELINE_STATUS='LOAD_ERROR' attempts=1`, `B5-SENTINEL-OK`

Code reads (firsthand, quoted): export gate `gh:8822-8826`; guarded lazy import `gh:5732-5746`; additive provenance `gh:3231-3241`; row-loop call site `gh:7738-7757`; run() provider selection `gh:11348-11357` (no `source=` for unpinned); `EXPECTED_STREAM_ERROR_TYPES gh:6452-6457`; status taxonomy `gh:739-764`.

## 5. Scope / byte-identity / EOL / coverage

- Scope: CLEAN — `git diff 203c030 --stat` = exactly the 4 declared files (+2043/-4); tree_audit scope PASS; untracked all under `handoffs/`, `qa_qc/reports/` (allowed).
- Byte-identity: CLEAN — tree_audit checked 639 tracked files, only the 4 declared differ.
- EOL: CLEAN — CR=0 byte-verified on `gemma_dataset_harvester.py`, `pyproject.toml`, `tests/test_kaggle_source.py`, `tests/test_kaggle_source_reads.py`; tree_audit EOL PASS (19 text files). `tests/test_remediation_p0p1_iter4.py` untouched.
- Tests: no existing test weakened beyond the two ratified deviations — `git diff 203c030 -- tests/test_kaggle_source.py` is one docstring addition + the single D2-rewritten test (same id, AST-based, strictly stronger); new file = 50 test items, all passing; mutation probes (section 6) prove they are not vacuous.
- Coverage of new file: B1-B8 all exercised (31 test functions, 50 items with parametrization).

## 6. Falsification / non-vacuity results (scratch copies under `C:\Users\jmc53\AppData\Local\Temp\opencode\`)

- Mutation A (`k2_mut_a`): `pin_report["pinned"] = False` -> `= True` (fail-open truthfulness). Result: **4 failed, 65 passed** — `test_pin_report_stays_false_when_revision_contradicts_the_pin`, `test_unknown_dataset_id_fails_loud_and_unpinned`, `test_missing_kagglehub_raises_clear_error_and_pipeline_statuses_it`, `test_module_imports_and_kaggle_source_fails_clearly_without_kagglehub`. Pin-truthfulness is pinned by tests. PASS (non-vacuous).
- Mutation B (`k2_mut_b`): `KaggleDatasetInfo.id = qualified_dataset_key(...)` -> raw `handle` (hard-coded/unqualified provider id). Result: **16 failed, 53 passed** — including `test_hf_and_kaggle_ids_sharing_a_string_do_not_collide`, all three `test_pinned_*_rows_flow_through_the_pipeline`, `test_export_gate_blocks_unpinned_provenance_and_accepts_the_pinned_sidecar`, `test_discover_returns_exactly_the_configured_pins_no_search`, `test_run_level_kaggle_config_selects_the_pinned_source`. Provider qualification is pinned by tests. PASS (non-vacuous).
- The real tree was not modified by these probes (scratch copies only; no commit/stash/checkout).

## 7. Failures

None.

## 8. Open flags for the next role

- `declared_license` is operator-declared in the pin entry, not read from Kaggle metadata; absence is honestly recorded as `null` and the existing `license_missing_policy` decides (auditor observation, deferred to the bounded-discovery task). Not a defect for pinned reads.
- Cache root defaults under system temp (`$GEMMA_KAGGLE_CACHE_DIR` override), is not auto-cleaned, and downloads are copy-through (double disk). Operator-managed; document in the living plan.
- Only the bulk open's `pin_report` feeds the sidecar extras; `_write_quarantine_provenance` deliberately not extended — conservative (export gate's `revision_pinned_bulk` requirement already blocks preview-only pins).
- Probe artifact worth knowing: `build_export_gate_report` expects the output ROOT (it appends the category itself, `gh:8913`); passing the category dir yields `VIEW_MISSING` view failures. Not a defect — my probe misuse, corrected in the final run.
- Coder's return checked claim-by-claim: 907/1 reproduced; pyflakes 0 reproduced; probes 0/13 exit 0 reproduced; `--help` lists `--kaggle-config`; scope/byte-identity/EOL reproduced; TESTS_ADDED 50 confirmed (50 items). No false claim found.

## 9. === HANDOFF RETURN ===

```
=== HANDOFF RETURN ===
TASK: KAGGLE-2 — Pinned Kaggle reads (second DatasetSource)
ROLE: QAQC
ITERATION: 1
MODE: A (repo access)
BASE_COMMIT: 203c030
HEAD_AT_RETURN: 203c030bdece6bbab7677b1e03b1cf2caf1f2d48
TREE_AT_RETURN: 3 modified, 1 staged-new, untracked (handoffs/, qa_qc/reports/ only)
REPORT_PATH: qa_qc/reports/KAGGLE-2_iter1_qa.md
BATTERY:
  pytest:           PASS 907 passed, 1 skipped | 0 failed (exit 0, 140.79s)
  pyflakes:         PASS exit 0 (module + both kaggle test files)
  probes-sentinel:  PASS exit 0 (0/13 confirmed)
  help:             PASS exit 0 (--kaggle-config listed)
  scope:            CLEAN (git diff 203c030 --stat = exactly the 4 declared files; tree_audit PASS)
  byte-identity:    CLEAN (639 tracked files checked; only the 4 declared differ)
  eol:              CLEAN (CR=0 byte-verified on all 4 touched files; tree_audit EOL PASS)
CRITERIA:
  B1 "pinned read"       MET — own probe: harvest_category via KaggleSource+fake client, harvested=1, 2 records, state kaggle:acme/code-pins HARVESTED, download call ('acme/code-pins/versions/3','data.csv'); discover returns exactly the pins, no search (gh:6044-6066)
  B2 "truthful pin"      MET — pinned=True only on exact pin; revision contradiction raises with pinned=False and zero downloads; export gate gh:8822-8826 blocks revision_pinned_bulk!=True -> 'REVISION_UNPINNED' (reproduced), real pinned sidecar resolves None / gate ALLOWED
  B3 "provenance"        MET — own probe vs base-203c030 AST payload: Kaggle sidecar = base 16 keys + exactly {provider,source_version,source_file,source_checksum,source_url,declared_license}; HF sidecar keys == base 16; schema provenance.v2 unbumped; declared_license None recorded when absent
  B4 "qualified id"      MET — ValueError on ''/':'/'a:b'/None/5; HF passthrough raw; kaggle state row namespaced, raw id absent
  B5 "optional dep"      MET — own sys.meta_path blocker subprocess: module imports, _kagglehub_module()=None, open_stream raises KaggleSourceError (pinned=False), pipeline records LOAD_ERROR attempts=1 — status, not crash
  B6 "failures"          MET — 401 -> LOAD_ERROR, attempts=1, next_eligible_at set, bounded error_detail; KaggleSourceError(RuntimeError) in EXPECTED_STREAM_ERROR_TYPES; taxonomy AST-identical to base, 11 statuses, no 12th
  B7 "bounded cache"     MET — own probe: 2 instances same pin v3 -> 1 download; v4 -> fresh download, v3 cache file intact; cache key owner__slug/v<version>/file, atomic tmp+fsync+replace
  B8 "no regression"     MET — 907/1/0 full suite; git diff tests/ = only the 2 kaggle files; harvest_category signature identical to base; run() unpinned path calls harvest_category with NO source= (gh:11354-11357); no live network in tests
FIRSTHAND:
  - B1 pipeline probe (own script qa_qc/reports/KAGGLE-2_iter1_qa_firsthand.py)   PASS — 11/11 checks, exit 0
  - B2 export gate on unpinned Kaggle provenance   PASS — 'REVISION_UNPINNED' on tampered sidecar; None on real; full gate ALLOWED/POLICY_RESOLVED
  - B3 provenance key-set probe vs base AST   PASS — +6 additive only; HF == base
  - B4 key validation + state namespace   PASS
  - B5 own meta_path blocker (subprocess)   PASS — import OK, LOAD_ERROR status, no crash
  - B6 auth->LOAD_ERROR + taxonomy frozen   PASS
  - B7 cache idempotency + version isolation   PASS
  - B8 HF default no-source= call path + tests/ scope   PASS
  - Non-vacuity mut_a (pin fail-open)   PASS — 4 failed / 65 passed (truthfulness tests catch it)
  - Non-vacuity mut_b (raw provider id)   PASS — 16 failed / 53 passed (incl. collision test)
  - Live kagglehub network download   NOT RUN — no credentials; no live network per fences (coder also ASSERTED only)
DISPOSITIONS:
  - D1 config file   ACCEPT — separate --kaggle-config verified behaviorally (help text, validate_kaggle_config bounded errors, run-level test in suite, r11 registry pins untouched and passing); ratified deviation, behavior sound
  - D2 AST rewrite   ACCEPT — rewrote test read firsthand: same id, AST-based, strictly stronger (no top-level kaggle import, exactly one guarded import in _kagglehub_module); my own blocker probe independently confirms the guarded-lazy behavior; no further test edits beyond D2 (diff shows only that one test)
FAILURES:
  none
FLAGS_FOR_AUDITOR:
  - declared_license is config-declared, not Kaggle-API-derived (null when absent) — deferred to bounded-discovery task; observation only
  - cache under system temp, not auto-cleaned, copy-through double disk — operator-managed; record in living plan
  - only the bulk pin_report feeds sidecar extras; quarantine provenance not extended — conservative, gate already requires revision_pinned_bulk
  - build_export_gate_report expects the output ROOT (gh:8913 appends category) — my probe initially passed the category dir and got VIEW_MISSING; probe misuse, not a defect
UNVERIFIED:
  - Real kagglehub network download against kaggle.com — NOT RUN (no credentials; offline fake-client path fully exercised instead)
  - pip resolution of the [kaggle] extra (kagglehub>=1.0.3,<2 / kaggle>=2,<3) — NOT RUN (pip not exercised; ranges match installed 1.0.3/2.2.5)
VERDICT: PASS
=== END RETURN ===
```
