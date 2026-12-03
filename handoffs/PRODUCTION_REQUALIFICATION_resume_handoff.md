# PRODUCTION_REQUALIFICATION — Resume Handoff (operator, session 2)

| Handoff field | Value |
| --- | --- |
| Issued | December 3, 2026 (second session of the phase) |
| Recipient | Operator resuming after the model server is back up |
| Parent brief | [`handoffs/PRODUCTION_REQUALIFICATION_operator_handoff.md`](PRODUCTION_REQUALIFICATION_operator_handoff.md) (unchanged, still binding) |
| Repo HEAD at issue | `1b24aad` on `main` (working tree clean apart from this file) |
| Ops workspace | `O:\Data\Programming\Github\DatasetHarvester_Ops\PRODUCTION_REQUALIFICATION_2026-12-03\` |
| Blocker | Local model endpoint `http://192.168.1.138:9931/v1` down; operator is remote, will start the server at home |
| Authorizations on record | Operator pre-authorized: run the full requalification without checking back (smoke → python pilot → four QA categories), pausing only for genuinely ambiguous policy decisions. Operator is the recorded reviewer for license / split-role decisions; apply the documented owner license policy (2026-11-29: allowlist accepted, NC/ND excluded, missing-license = allow-with-warning) where it resolves cleanly, escalate genuinely new/ambiguous cases. |

This document records the completed offline preparation and the exact resume
procedure. The parent brief's acceptance criteria and return contract are
unchanged; where this file and the parent differ on procedure detail, this file
is the operative one.

## Completed in session 1 (all evidence in the ops workspace)

1. **Snapshot / rollback reference** — `snapshot\SNAP-20261203-PROD-BASE\`
   (`OPS` = the ops workspace above): consistent SQLite backup of
   `harvester_state.db` (source and backup both `PRAGMA integrity_check = ok`),
   full copy of `harvested_datasets\` (164 files, SHA-256 manifest
   `checksums.sha256`), copy of `configs/production_categories.yaml`, and
   `snapshot_metadata.json` (base commit `8fd02a4`, DB sha256
   `70bfab185a1d9f46d5999299dab19bf5d57b278dbbad4da5cbad70b4a6245016`).
   No concurrent harvester writes were running at capture time.
2. **Candidate copy** — `candidate\` in the ops workspace: its own output root
   (`candidate\harvested_datasets\`), its own state DB (byte-identical to the
   snapshot), and `production_categories_candidate.yaml` with **absolute**
   `harvester.output_dir` / `harvester.state_db` pointing inside the candidate.
   Both resolved paths verified (preflight `[paths] PASS`).
3. **Baseline `--export-check` on the candidate** — exit `3`, **98/98 contributors
   BLOCKED/LEGACY_PROVENANCE** (python 35, chemistry 20, biology 20, physics 13,
   electrical 10), `rows_considered = 30237`, `view_failures_total = 0` —
   **identical to the documented production baseline; no starting differences.**
   Preserved in `candidate\`: `baseline_export_gate_report.json`,
   `baseline_export_check.log`, `baseline_contributor_inventory.tsv` (98 rows:
   category, dataset, revision, rows, verdict, reason, state license, state
   status), `preflight_offline.log`.
4. **Repo bookkeeping** — commit `1b24aad` finalized the previous session's
   closeout-document edits. Offline preflight passes everything except the
   endpoint check (expected failure while the server is down).
5. **Live-phase tooling staged** in the ops workspace:
   - `smoke\smoke_categories.yaml` — isolated smoke config (ops paths, `top_k: 3`,
     `max_samples_per_dataset: 50`, python only; the checkout's `live_smoke\`
     stays untouched).
   - `tools\recover_category.py <cat>` — recovers every baseline contributor of a
     category through the documented CLI (`--recover <id> --category <cat>`,
     state rows only, staging preserved), driven by
     `baseline_contributor_inventory.tsv`.
   - `tools\preserve_evidence.py <cat> <tag>` — snapshots the shared manifest,
     export report, the category's views (with SHA-256), the staging-sidecar
     inventory, a consistent DB backup and a per-contributor state extract into
     `evidence\<tag>_<cat>\` **after each category run**, because subsequent runs
     overwrite the shared files.

## Resume procedure (when the model server is up)

All commands from the repo root (`O:\Data\Programming\Github\Dataset Harvester`);
`$OPS = O:\Data\Programming\Github\DatasetHarvester_Ops\PRODUCTION_REQUALIFICATION_2026-12-03`.

1. **Preflight with chat probe** (parent brief §Pilot 1 — confirm the configured
   model `unsloth/gemma-4-31B-it-GGUF:Q4_K_XL` is listed and the chat completion
   actually completed):

   ```powershell
   python live/preflight.py --config "$OPS/candidate/production_categories_candidate.yaml" --chat
   ```

2. **Isolated smoke run** (runbook success = run finishes, statuses known, ≥1
   record, manifest written, no `GEMMA_ERROR` storm):

   ```powershell
   python gemma_dataset_harvester.py --config "$OPS/smoke/smoke_categories.yaml"
   ```

3. **Python pilot** (parent brief §Pilot 1 — first candidate category):

   ```powershell
   python "$OPS/tools/recover_category.py" python
   python gemma_dataset_harvester.py --config "$OPS/candidate/production_categories_candidate.yaml" --category python
   python gemma_dataset_harvester.py --config "$OPS/candidate/production_categories_candidate.yaml" --export-check
   python "$OPS/tools/preserve_evidence.py" python rq1
   ```

   Inspect before expanding (parent brief §Pilot 1): source coverage against the
   35 baseline python contributors (sources not re-selected by ranked discovery
   are recorded as **unresolved, not failures**), staging sidecars present,
   withheld/holdout rows, per-contributor export verdicts, actual acquired
   revision and source split per requalified contributor. Failed or zero-yield
   retries and old rows still visible after requalification are recorded.

4. **QA categories**, one at a time in this order (evidence preserved after each):
   `physics`, `chemistry`, `biology`, `electrical` — same four commands as step 3
   with the category substituted.

5. **Policy decisions** — `--decide-license` / `--decide-split-role` for
   `REVIEW_MISSING` / `REVIEW_CUSTOM` / `REVIEW_AMBIGUOUS` licenses and unknown
   split roles, with `--decided-by` = the operator, an evidence note naming the
   configuration and revision reviewed, per the authorization block above.
   `HOLDOUT_SPLIT` stays blocked independently of license review. Escalate a
   missing-source or exclusion decision if the CLI cannot produce the intended
   candidate.

6. **Acceptance** — full-profile `--export-check`: exit `0`, zero blocked
   contributors, zero view failures. Reconcile accepted counts and hashes against
   the baseline inventory (missing contributors, duplicate-only sources, yield
   changes, withholding). An empty candidate leaves the intended release set
   unresolved.

7. **Return** — write the operator report to
   `qa_qc/reports/PRODUCTION_REQUALIFICATION_operator_report.md` using the TASK
   block in the parent brief, then commit it. Keep runtime corpora, databases and
   credentials in the ops workspace, never in the repo.

## Fences (unchanged from the parent brief and repo protocol)

- Never write into the production `harvested_datasets\` or `harvester_state.db`
  in the checkout; all runs go through the candidate copy. The snapshot is the
  rollback and stays untouched.
- The shipped `configs/production_categories.yaml` is not edited during this
  phase; the candidate profile is a copy in the ops workspace.
- Runtime evidence (corpora, DBs, smoke output, snapshots) stays in the ops
  workspace; only reports and handoffs are committed.
- Missed sources after recovery are **unresolved by design** — a category-level
  exit `0` does not clear them; they belong in the report and the promotion
  decision.
