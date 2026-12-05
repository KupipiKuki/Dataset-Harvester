# PRODUCTION_REQUALIFICATION — promotion re-review (independent gate)

## 1. Header

| Field | Value |
| --- | --- |
| Task | PRODUCTION_REQUALIFICATION — promotion package re-review after auditor `HOLD_PROMOTION` |
| Role | AUDITOR (independent re-review; fresh gate, not the original review's author) |
| Provider substitution | Configured `mistral` integration rejects its key (`Invalid API Key`); this review runs `opencode/mistral-large-4` — same Mistral Large 4 family as the intended `mistral/mistral-large-latest`. Recorded per substitution policy; no effect on read-only evidence. |
| Base commit (REVIEWED_HEAD) | `9885a61` (HEAD of `main`, clean tree) |
| Date | 2026-12-05 |
| Tree state | `git status --porcelain` empty; only new file is this report |
| Candidate | `O:\Data\Programming\Github\DatasetHarvester_Ops\PRODUCTION_REQUALIFICATION_2026-12-03\candidate` |
| Mode | Read-only verification of the remediation package; DBs opened `mode=ro&immutable=1`; one throwaway `sqlite3.backup` written to the approved temp dir and deleted; nothing in source/tests/probes/config/evidence/candidate modified |
| Inputs | `PRODUCTION_REQUALIFICATION_promotion_review.md` (HOLD, untouched), `PRODUCTION_REQUALIFICATION_promotion_remediation.md`, `PROMOTION_RULING_2026-12-05_correction.md`, `PROMOTION_RULING_2026-12-05_fingerprint.json`, `PROMOTION_RULING_2026-12-05_refrozen_fingerprint.json`, candidate `promotion_readiness_fingerprint_refrozen.json`, `PRODUCTION_REQUALIFICATION_final_return.md`, `PRODUCTION_REQUALIFICATION_handoff_verification.md`, candidate `PROMOTION_READY.md` |

## 2. Commands run + trimmed output

- `python -c …` sha256 of `candidate\frozen_harvester_state_v10.db` → `a46f59971ee85f6a2f95b51684f730183b9c743d15653be51102c08e5f400f93`; `candidate\harvester_state.db` → `7ca005c93dc7d0bfc4984343c0eac337ce1a446ddea86ad62a25fe65014bb0a0`; both 24,432,640 bytes.
- `python -c …` read-only (`immutable=1`) table scan of both DBs → both `quick_check=[('ok',)]`, `user_version=10`, 10 tables; row counts 279 / 58 / 1 / 9 / 5 / 32,251 / 32,295 / 31,218 / 326 / 6; per-table digests (consistent repr-serialization) **identical across live and frozen for all ten tables**.
- `python -c …` fresh `sqlite3.backup` of the live DB (temp dir, deleted after) → sha256 `a46f5997…` **exactly** — root cause of the original mismatch proven: the original fingerprint hashed a consistent backup, not the live file.
- `python -c …` replay artifact hashes → full replay report `e897abcc60cc560ce95fdfcd2efc02de8775be106cd25a93ce062703d6a51791`; both replay-dir DB copies `a46f5997…`; candidate refrozen fingerprint `6b3c169af09a311207e50b9b6f1ffa31a02e4bf1f7f1a8fcfd1aa570711e1b3d`.
- `python -c …` JSON comparison → refrozen repo copy == candidate copy as JSON; original repo copy == candidate copy as JSON; `views`/`archives`/`gate`/`duplicate_report`/`total_rows`/`harvest_manifest`/`tree_files`/`tree_sha256` unchanged between original and refrozen fingerprints.
- `python -c …` candidate artifact hashes → all 10 view files (rows + sha256) match fingerprint; `export_gate_report_post_deferral.json` `6f8b0212…` match; `duplicate_report_post_deferral.json` `023e5e01…` match; `harvest_manifest.json` `e9f62b28…` match; all 5 deferred archives match; `harvested_datasets` file count 300 = `tree_files`.
- `python -c …` firsthand header-denominator recount over all 29,337 view rows → 68,114 all matching-header pairs; 11,356 cross-split pairs; 68 distinct cross-split header values; largest electrical group 319×33 = 10,527 cross pairs = 0.9270 of 11,356; next electrical group 90×5 = 450; combined 10,977 = 0.9666 ≈ 96.7%.
- `python -m pytest tests/test_retire_source.py tests/test_defer_source.py tests/test_duplicate_report.py -q` → **71 passed** in 23.13s.
- `git status --porcelain` → empty; `git log -1 --oneline` → `9885a61 promotion: HOLD remediation - recover/preserve frozen DB a46f5997 …`.

## 3. Per-criterion table

| # | Criterion (from re-review task) | Verdict | Evidence |
| --- | --- | --- | --- |
| 1 | Frozen DB exists; sha256 = `a46f5997…` | PASS | `candidate\frozen_harvester_state_v10.db`, hashed firsthand: exact match |
| 1b | Live DB sha256 = `7ca005c9…` | PASS | `candidate\harvester_state.db`, hashed firsthand: exact match |
| 1c | Both `quick_check` ok / `user_version` 10 | PASS | Both DBs, read-only: `ok`, 10 |
| 1d | Ten tables: row counts + per-table digests identical live vs frozen | PASS | Counts 279/58/1/9/5/32,251/32,295/31,218/326/6 match fingerprint; all ten tables byte-identical content under one consistent digest (live == frozen); fresh `sqlite3.backup` of live reproduces `a46f5997…` exactly, proving the two files are the same logical DB in different byte layouts |
| 2 | Gate replay (full tree + frozen DB): exit 0, 29,337 / 90 / 0 / 0, 9 retired, 5 deferred, report sha `e897abcc…` | PASS | `evidence\promotion_replay_full_20261205T120312Z\replay.log` `# exit: 0`, "90 contributor(s), 0 blocked, 29337 row(s)"; report JSON fields `rows_considered=29337, contributors_total=90, contributors_blocked=0, view_failures_total=0, retired_sources=9, deferred_sources=5`; report sha256 `e897abcc…` firsthand; replay-dir DB copy sha `a46f5997…` (replay used a copy) |
| 2b | Views-only replay correctly blocks `LEGACY_PROVENANCE` (not a defect) | PASS (expected behavior) | `evidence\promotion_replay_20261205T120254Z\replay.log` `# exit: 3`, all 90 contributors `EXPORT-BLOCKED … LEGACY_PROVENANCE`; report shows 90/90 blocked with reason `LEGACY_PROVENANCE`; full-tree replay of the same views + frozen DB passes — confirms the gate requires staging sidecars, and the views-only block is correct gate semantics |
| 2c | Frozen DB hash unchanged before/after replay | PASS | Frozen file mtime 07:02:43 predates replay dirs 07:03; hash re-verified after replay = `a46f5997…` |
| 3 | Refrozen fingerprint complete and consistent | PASS | Candidate copy sha `6b3c169a…` (as recorded in remediation); repo copy `qa_qc\reports\PROMOTION_RULING_2026-12-05_refrozen_fingerprint.json` JSON-identical (byte sha differs only by formatting/LF); records old fingerprint DB hash `a46f5997…`, frozen backup hash + path, live hash `7ca005c9…`, ten logical digests, `gate_replay` block (exit 0 / 29337 / 90 / 0 / 0 / 9 / 5 / report sha / replay dir), `header_denominator` block; views/archives/gate/duplicate/tree sections unchanged from original fingerprint (JSON-compared) |
| 4 | Header denominator accurate | PASS | Firsthand recount from the 29,337 checked view rows: 68,114 all pairs; 11,356 cross-split; 68 distinct; electrical 319×33=10,527 = 92.7% of 11,356; +450 (90×5) = 10,977 = 96.7%; duplicate report `pair_split` cross-split 11,322+34 = 11,356 corroborates; correction `.md` matches the original review's evidence-correction section; 68-value acceptance stands |
| 5 | No unexplained candidate/evidence mutation | PASS | All 10 candidate views + gate report + duplicate report + manifest + 5 archives match the original fingerprint hashes (re-hashed now); tree file count 300; original candidate fingerprint untouched (db hash still `a46f5997…`, mtime 03:52); original review/ruling/final-return repo artifacts unmodified since commit `9885a61` (git clean); candidate marker `PROMOTION_READY.md` = HOLD ("Do not promote or modify"); replays live under `evidence\` |
| 6 | Focused tests + repo state | PASS | 71 passed; HEAD `9885a61`; `git status --porcelain` empty |

## 4. Firsthand checks

- **Frozen/live DB identity** — both files 24,432,640 bytes; frozen sha `a46f5997…` (matches the hash recorded in the original fingerprint), live sha `7ca005c9…`; both `quick_check ok`, `user_version 10`, 10 tables; row counts match the refrozen fingerprint exactly (harvested 279, license 58, split 1, retired 9, deferred 5, content_index 32,251, content_category 32,295, canonical_owner 31,218, schema_map_cache 326, harvest_meta 6); all ten tables identical between the two files under an independent per-table digest. Root cause of the original HOLD proven: `sqlite3.backup` of the live file yields exactly `a46f5997…`.
- **Gate replay** — `promotion_replay_full_20261205T120312Z`: `# exit: 0`, 29,337 rows, 90 contributors, 0 blocked, 0 view failures, 9 retired, 5 deferred; `replay_export_gate_report.json` sha `e897abcc…`; its DB copy is the frozen DB (`a46f5997…`); per-category view hashes inside the replay report equal the fingerprint view hashes. Views-only replay `promotion_replay_20261205T120254Z`: exit 3, 90/90 `LEGACY_PROVENANCE` — correct gate behavior (staging sidecars required), not a defect.
- **Refrozen fingerprint** — complete: `db.original_fingerprint_sha256` = `db.frozen_backup_sha256` = `a46f5997…`, `db.live_file_sha256` = `7ca005c9…`, `frozen_backup_path` points at the verified frozen file, ten `logical_digests`, `gate_replay`, `header_denominator`, `supersedes` note; all content sections unchanged from the original fingerprint.
- **Header denominator** — recomputed from scratch over all 29,337 view rows (header field, non-blank): 25,380 distinct header values overall; 68,114 all-pairs; 11,356 train/eval cross-split pairs; 68 distinct cross-split values; top electrical group 319 train × 33 eval = 10,527 (92.70%); second 90×5 = 450; combined 96.66% ≈ 96.7%. Matches correction, remediation, refrozen fingerprint, and the original review.
- **No mutation** — candidate views/artifacts re-hashed now and match; repo clean; marker HOLD; replay confined to `evidence\`; temp backup deleted.

## 5. Scope / byte-identity / EOL / coverage

- Scope: repo `qa_qc/reports/` (one new file: this report), ops candidate + evidence read-only. No writes to source/tests/probes/config/evidence; no DB opened writable (`immutable=1`); the single backup went to the approved temp dir and was removed.
- Byte identity: frozen DB and both replay DB copies byte-identical at `a46f5997…`; live file byte-identical at `7ca005c9…`; refrozen fingerprint repo/candidate copies JSON-identical (byte sha differs only by line-ending/formatting — same convention as commit `29d05bb`; original review likewise compared "identical JSON").
- Coverage: all six task checkpoints executed; all ten views, five archives, gate report, duplicate report, manifest re-hashed; header math recomputed from raw views; 71 focused tests rerun.

## 6. Falsification results

- Attempted to disprove live/frozen logical identity with an independent digest over all ten tables — identity holds (could not falsify).
- Attempted to reproduce the refrozen fingerprint's recorded per-table digest hex with several standard serializations — not reproducible (algorithm not documented); this weakens nothing material because live==frozen was proven with my own consistent digest and row counts match; recorded as an observation, not a defect.
- Attempted to find candidate mutation by re-hashing every fingerprinted artifact after the replay — all match; frozen DB mtime predates the replay and its hash is unchanged.
- Attempted to read the views-only replay as a gate defect — falsified: the full-tree replay of the same views passes, so the `LEGACY_PROVENANCE` block is the gate correctly requiring provenance sidecars.

## 7. Findings (auditor)

- **[material — resolved]** The original blocking finding (live DB `7ca005c9…` vs frozen fingerprint `a46f5997…`) is fully reconciled: the frozen file matching the recorded hash exists and is preserved; a fresh `sqlite3.backup` of the live DB reproduces `a46f5997…` exactly, proving the two files are one logical database in different byte layouts; all ten tables are identical; the gate replays at exit 0 on the frozen DB + full checked tree. No REQUIRED-CHANGES.
- **[observation]** The refrozen fingerprint's `logical_digests` hex values use an undocumented serialization; an independent verifier cannot reproduce those exact hex strings, only the live==frozen identity (proven here with a consistent method) and the row counts (which match). Suggest recording the digest algorithm in a future fingerprint revision.
- **[observation]** Repo and candidate copies of the refrozen fingerprint are JSON-identical but not byte-identical (sha `9e8f70d9…` vs `6b3c169a…`, formatting/LF only). Consistent with existing convention; suggest byte-normalizing copies in future freezes.
- **[observation]** Candidate marker correctly remains HOLD pending this re-review; on approval the operator should flip `PROMOTION_READY.md` to PROMOTION READY and cite this report, per the marker's own instruction.

## 8. Open flags for the next role

- On `APPROVE_PROMOTION`, the orchestrator/operator may mark the candidate promoted and update `PROMOTION_READY.md` + `handoffs/README.md` backlog row ("Candidate promotion ⛔ ON HOLD") to approved, referencing this report.
- The two observations above are non-blocking suggestions for the next fingerprint tooling revision.

## 9. Return block

```text
=== HANDOFF RETURN ===
role: AUDITOR
TASK: PRODUCTION_REQUALIFICATION
REVIEWED_HEAD: 9885a61
FROZEN_DB: a46f59971ee85f6a2f95b51684f730183b9c743d15653be51102c08e5f400f93 (matches a46f5997)
LIVE_DB: 7ca005c93dc7d0bfc4984343c0eac337ce1a446ddea86ad62a25fe65014bb0a0 (logical identity proven)
GATE_REPLAY: PASS 29337/90/0/0
REFROZEN_FINGERPRINT: candidate\promotion_readiness_fingerprint_refrozen.json sha256 6b3c169af09a311207e50b9b6f1ffa31a02e4bf1f7f1a8fcfd1aa570711e1b3d (repo copy qa_qc/reports/PROMOTION_RULING_2026-12-05_refrozen_fingerprint.json, JSON-identical)
HEADER_DENOMINATOR: 68114 all / 11356 cross-split / 10527=92.7% / +450=96.7%
CANDIDATE_MUTATION: NONE
REQUIRED_CHANGES: NONE
VERDICT: APPROVE_PROMOTION
=== END HANDOFF RETURN ===
```
