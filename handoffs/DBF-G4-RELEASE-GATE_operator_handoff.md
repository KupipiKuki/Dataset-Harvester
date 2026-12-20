# DBF-G4-RELEASE-GATE — operator handoff (release gate + subset builder)

**Task:** DBF-G4-RELEASE-GATE (design record
`handoffs/DBF-G4-RELEASE-GATE_design.md`; agreement row G4 of
`CA_DATABASE_FINALIZATION_HANDOFF.md`).
**Code state:** `HARVESTER_VERSION = "0.10.0-exec1c"`, `SCHEMA_VERSION = 11`
(both unchanged).
**Audience:** the release operator — the person who turns an approved
candidate into a released corpus package.

---

## 1. The rule this enforces

**Release nothing but a package whose full intended views pass the release
gate with exit 0.** An approved-contributor list alone does not remove rows
from the materialized views, and a completed harvest route can still carry
blocked contributors. The release gate closes that gap: it verifies the
FROZEN package — the exact bytes being released — end to end, not the live
working tree.

## 2. Workflow: candidate snapshot -> subset -> gate -> receipt -> decision

1. **Isolate the candidate.** Work from a candidate snapshot (harvest
   complete, `--export-check` reviewed, CA request cleared). The source
   candidate is described by its `categories.yaml` (the spec names it);
   nothing else is read.
2. **Write the release spec** (`SPEC.json`, strict schema):

   ```json
   {
     "schema_version": 1,
     "destination_scope": "private-internal",
     "categories": ["pycode"],
     "approved_contributors": [
       {"dataset_id": "org/alpha", "category": "pycode",
        "revision": "rev-alpha", "rows": 3}
     ],
     "package_dir": "release_pkg",
     "source_config": "categories.yaml",
     "report_path": "release_receipt.json",
     "expected_view_hashes": {"pycode": {"train.jsonl": "<64-hex>"}},
     "expected_manifest_sha256": "<64-hex>"
   }
   ```

   - `destination_scope` must be exactly `"private-internal"` — public or
     unknown scopes are refused outright (this pipeline has no public
     release path).
   - `approved_contributors` is the REVIEWED ledger from the Corpus
     Architect: the exact `(dataset_id, category, revision)` set with the
     reviewed row counts. Reconciliation is exact — one extra, one
     missing or one differing count blocks.
   - `source_config` is build-only (`--release-gate` rejects it);
     `expected_view_hashes` / `expected_manifest_sha256` /
     `report_path` are optional pins (64-hex, lowercase).
3. **Build the subset package** (optional — a full-candidate package is
   just a spec that approves everything in scope):

   ```bash
   python gemma_dataset_harvester.py --release-build SPEC.json
   ```

   The build holds the SOURCE run lock for its read phase, copies a
   consistent SQLite backup of the source state DB (source untouched,
   `integrity_check ok`), writes ONLY the approved contributors' rows
   into the package views, copies their staging + provenance sidecars
   byte-exact, writes a redacted `release_config.yaml` (api_key empty)
   and `release_package_manifest.json`, then **runs the release gate on
   the built package** and writes the receipt. `package_dir` must not
   exist or be empty; the build lands via temp-dir + rename, so there is
   never a partial package.
4. **Gate an existing package** (re-verification, e.g. after review or
   transport):

   ```bash
   python gemma_dataset_harvester.py --release-gate SPEC.json
   ```

   The gate is READ-ONLY over `package_dir` (the package state DB is
   copied to a temp file before it is opened); it writes only the
   receipt, and `report_path` inside the package is refused.
5. **Read the receipt and decide.** Default receipt path:
   `<package_dir>.release_gate_report.json` (a sibling, never inside the
   package). `status: "passed"` + `exit_code: 0` + empty `issues` is the
   ONLY releasable state; anything else is `"blocked"` with sorted
   machine-readable issue codes (see §5).

## 3. Exit codes

| Code | Meaning | Action |
|------|---------|--------|
| 0 | Gate passed — receipt `status: "passed"`, `issues: []` | Package is releasable pending owner sign-off |
| 3 (`RUN_EXIT_EXPORT_BLOCKED`) | Gate blocked — blocked receipt written with sorted issue codes | Fix the package/spec per the codes; re-gate |
| 2 (`RUN_EXIT_LOCKED`) | Build only: the source run lock is held | Nothing was built; find the holder or `--unlock` |

Precondition faults (bad spec JSON, missing/invalid
`release_config.yaml`, missing/invalid manifest, missing package dir or
state DB) are loud bounded single-line `ValueError`s — NOTHING is created
or written, including no receipt.

## 4. Refusal cases (loud, before any work)

- Two or more action levers in one invocation, or a release lever with
  any harvest knob (`--workers/--timeout/--no-schema-cache/
  --kaggle-config/--discovery-config`) or scoping/input modifier
  (`--category`, `--dataset`, `--decision*`, `--retire-*`, `--defer-*`,
  `--duplicate-*`) — the LEVER-GUARD-1 pre-work refusal. The release
  levers need no `--config`; the spec is self-contained.
- Spec faults: unknown/missing keys, `schema_version != 1`, destination
  scope not exactly `private-internal`, empty/duplicate categories or
  contributors, `rows` not an exact integer `>= 1`, contributor category
  out of scope, malformed expected-hash pins, `report_path` inside
  `package_dir`, `source_config` on `--release-gate` (or missing on
  `--release-build`).
- Build faults: `package_dir` exists and is not empty, source config
  missing/invalid, source state DB missing, source view failing the
  strict scan (missing/unreadable/malformed).

## 5. Blocked-receipt issue codes

`DESTINATION_SCOPE` (spec or manifest not private-internal),
`MANIFEST_MISMATCH` (manifest shape/fields vs spec or actual views),
`MISSING_FILE` / `EXTRA_FILE` / `HASH_MISMATCH` (frozen file set or
bytes), `EXPECTED_MANIFEST_MISMATCH` / `EXPECTED_VIEW_HASH_MISMATCH`
(operator pin), `VIEW_HASH_MISMATCH` (recomputed view vs manifest),
`VIEW_FAILURE` (strict view scan), `EMPTY_VIEW` (train/eval rows == 0),
`EXPORT_GATE_BLOCKED` (contributor verdict not ALLOWED, or none),
`MISSING_CONTRIBUTOR` / `EXTRA_CONTRIBUTOR` / `ROW_MISMATCH`
(approved-ledger reconciliation), `SPLIT_LEAK` (same content in train and
eval), `SPLIT_OWNERSHIP` (content_index split missing/contradicted),
`CONFIG_PATH_MISMATCH` (release_config paths escape the package layout),
`STATE_DB_UNREADABLE` (package DB cannot be opened).

## 6. Frozen-package immutability

The package is immutable from the moment it is built: the gate never
writes inside `package_dir` (no lock, no report, no DB touch — the state
DB is verified on a temp copy), and the manifest pins every file's
sha256/bytes. Any byte change after the build is a `HASH_MISMATCH`
block. Keep the receipt and the spec with the released package as the
review evidence trail.

## 7. Relationship to `--export-check` and the CA approved ledger

`--export-check` is the LIVE gate over a working corpus; the release gate
is the FROZEN gate over the exact package bytes and adds what
`--export-check` cannot check: manifest integrity, view/hash
reconciliation, nonempty counts, exact approved-ledger reconciliation
against the CA-reviewed contributor list (owner/CA review, G3
disposition), destination scope and cross-package train/eval split
integrity. Passing `--export-check` on the source candidate is necessary
context but never sufficient — only the release gate's exit 0 covers the
released artifact.

## 8. Downstream acceptance receipt and correlated release-delivery trace (Sol G3/G4 closure)

The CA G3 acknowledgement (`architect_decision.ack.json`) confirms local
disposition persistence only; it is not release acceptance. A release delivery
must retain one correlated trace tying together:

1. the CA disposition identity — `disposition_id`, `architect_decision.json`,
   `architect_decision.ack.json` and the byte-identical outbox envelope
   (request/record/seal/payload hashes);
2. the frozen package exact identity — `release_package_manifest.json` sha256;
3. this gate's receipt (`release_gate_report.json`) with `status: "passed"`,
   `exit_code: 0`, `issues: []` and `manifest.sha256` equal to (2); and
4. a downstream **consumer receipt** (`consumer_receipt.json`, kind
   `corpus-architect-downstream-consumer-receipt`, schema_version 1) produced
   by the receiving training/intake consumer that verifies, before
   acceptance: disposition↔package correlation (approved contributors/revisions
   match the package manifest), every package file hash/bytes against the
   manifest and no extra/missing files, manifest/gate receipt hash equality,
   nonempty train/eval views per category, split integrity `ok`, destination
   scope `private-internal`, and the disposition's CA record/seal/decision/ack/
   envelope/evidence pins; it records `accepted: true`, `accepted_at`,
   `consumer`, and the check results.

Retain the trace together (e.g. CA `release_trace/<request_id>/`):
`release_spec.json`, the gate report(s), `release_package_manifest.json` (and
the frozen package bytes), copies of the disposition decision/ack/envelope and
evidence manifest, `consumer_receipt.json`, and a `release_delivery_trace.json`
/ `.md` summary with all hashes; an offline verifier (`release_trace/verify_release_trace.py`)
re-checks every cross-pin and package file hash without network. First live
closure trace: CA `REQ-2026-12-20-002` / `DISP-REQ-2026-12-20-002-attempt-1`,
frozen package manifest sha256
`e893505d69507d5b4e3dd7fd68ad61d66d634fada53649fb21231d4640b38829`,
gate exit 0, consumer `private-internal-training-intake` accepted.
