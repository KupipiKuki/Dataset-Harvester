# DBF-G1 / DBF-G2 — Harvester-side scope note (DRAFT, for owner sign-off)

**Status:** DRAFT. The implementation tasks are **Corpus Architect** tasks
(`DBF-G1-POLICY`, then `DBF-G2-LIFECYCLE`). This note records the Harvester
contract they rely on and confirms **no Harvester production code change is
expected** for G1/G2. The design record is
`C:\Git\Corpus Architect\docs\DESIGN_DATABASE_FINALIZATION.md`; the contracts are
`handoffs/DBF-G1-POLICY_{coder,qaqc,auditor}_handoff.md` and
`handoffs/DBF-G2-LIFECYCLE_{coder,qaqc,auditor}_handoff.md` in the CA repo.
The agreement this implements is `CA_DATABASE_FINALIZATION_HANDOFF.md` in this
repo (`0294cff`, verified baseline CA `ced76ba` / Harvester `e6daa72`).

## Harvester contract relied upon (shipped; read-only for G1/G2)

- **`--decide-license`** (one action lever; lock-guarded; idempotent):
  `--config CFG --category CAT --decide-license DATASET --decision allow|block
  --decision-sha REVISION --decided-by WHO --decision-note NOTE`.
  Writes `license_decisions(dataset_id, category, sha, decision, decided_by,
  decided_at, note)` keyed `(dataset_id, category, sha)`; `sha` is the staging
  sha-key = the concrete dataset revision (`_dataset_sha_key`). The table stores
  the latest decision per key.
- **Export gate (`--export-check` report):** `contributors[]` entries carry
  `dataset_id, category, revision, rows, views, verdict, reason, state_license,
  state_status`. A decision row resolves the contributor: `allow` → `verdict
  ALLOWED`, `reason DECISION_ALLOW`; `block` → `verdict BLOCKED`, `reason
  DECISION_BLOCK`; the decision wins over policy; lookup is exact
  `(dataset_id, category, sha)`. `contributors_blocked > 0` → exit 3.
- **Request tombstones (TOMB-1):** `request_tombstones(request_id, opened_at)`
  is a per-attempt-DB local marker. `--open-request <id>` and `--clear-request
  <id>` are one-action, idempotent; `--list-requests` prints `OPEN REQUESTS (n):`
  / `REQUEST <id> opened_at=<ts>` or `No open request tombstones - the harvester
  holds no open requests.` (exit 0). The CA probes local markers only through
  `--list-requests` and closes them only through `--clear-request` (never by
  reading/writing the SQLite file).
- **Attempt isolation:** each attempt's generated `categories.yaml` points
  `state_db` and `output_dir` into the attempt dir; the CA generates one config
  per attempt with a single category.

## Existing Harvester coverage (no new production task expected)

`tests/test_remediation_p0.py` (verdict matrix, per-revision decisions, CLI
export-check → decide-license → recover, decision evidence persisted),
`tests/test_lever_guard.py` (`--decide-license`/`--decision-sha`/`--category`
combinations), `tests/test_request_tombstone.py` (open/clear/list semantics,
idempotence, malformed-id safety, isolation).

## Optional carry

If QAQC finds an uncovered orchestrated CLI combination (for example
`--decide-license` with `--category` + `--decision-sha` on a real generated
config, or the exact `--list-requests` text), add a small contract-pin test task
in the Harvester repo; no production code change is anticipated. G3 (Project
Architect caller/disposition), G4 (whole-view release gate) and G5 (evidence,
locking, secret redaction) remain separate follow-ups.
