# Gemma Local Dataset Harvester for NCM Specialist Roster

Automated local dataset discovery, deduplication, schema mapping, freshness auditing, and train/eval splitting for Next-Concept Modeling (NCM) specialists.

## Contents
- `categories.yaml` — Declarative expert category roster (Physics, Chemistry, Biology, Electrical, Power Systems, Python, Java) and local Gemma endpoint config.
- `gemma_dataset_harvester.py` — End-to-end harvester querying top-20 downloaded, liked, and trending HuggingFace datasets, tracking upstream `sha`/`last_modified` in SQLite, mapping columns via local Gemma, slicing Python ASTs, and writing `train.jsonl` / `eval.jsonl` / `quarantine.jsonl`. The split guarantee is the one under test: every distinct content hash (and every formatting variant of the same canonical code) owns exactly ONE split, stable across re-runs and ratio changes. It is not a claim about semantic or question-level duplication — QA records that share a prompt but differ in answers are not grouped (see the P1-6 remediation item in `docs/HARVESTER_OPTIMIZATION_AND_REMEDIATION_REPORT.md`), and no export is release-ready until `--export-check` resolves every contributor's license decision.
- `tests/` — Full mock test suite (no network, no `datasets` install needed): `python -m pytest tests -q`.
- `pyproject.toml` — packaging + tested dependency ranges (see "Dependencies" below).
- `.github/workflows/ci.yml` — GitHub Actions: pytest + pyflakes + coverage on Python 3.11/3.13/3.14, both freshness worlds, probe sentinel, parallel-speed de-flake leg.

## Quickstart
```bash
pip install -e ".[dev]"   # runtime deps + pytest/pyflakes/coverage
python -m pytest tests -q
```
(or: `pip install -r requirements.txt` for runtime-only, then install
pytest yourself — requirements.txt carries no dev tools since R-16.)

### Run Against a Local OpenAI-Compatible Model
The shipped `categories.yaml` / `configs/production_categories.yaml` point
`local_llm.base_url` at the owner's llama.cpp router
(`http://192.168.1.138:9931/v1`, model `unsloth/gemma-4-31B-it-GGUF:Q4_K_XL`).
Edit `local_llm` for your own server. Any OpenAI-compatible endpoint works; for
a plain Ollama host the equivalent block is:

```yaml
local_llm:
  model: "gemma3:12b"          # or any served model
  base_url: "http://localhost:11434/v1"
  api_key: "local-no-key"
```

```bash
python gemma_dataset_harvester.py --config categories.yaml --category python
```

Note: the `java` category is not freshness-checked unless the optional
`dataset_freshness_auditor` package is installed (see
`docs/FRESHNESS_AUDITOR_CONTRACT.md`). Run `--category python` (or
`power_systems`) for a verified corpus.

## Run notes (post-R-16 operational contract)

**Record-size budget.** Each category's `seq_len` derives the per-record
character budget (`max_chars = seq_len * 4`, clamped to [200, 8000]). The
SHIPPED `categories.yaml` sets `seq_len: 256` on all seven categories, so the
effective budget is **1024 chars per target** — a deliberate tightening from
the pre-R-11 universal 1200 (`seq_len: 300` equivalent). Targets of 1025–1200
chars the old budget kept are now dropped by design. If your training run
wants the wider window back, set `seq_len: 300` per category — an OWNER config
decision, not a code change.

**Concurrent runs (lockfile).** The whole run — harvest, `--revise`, and
every mutating recovery action — holds a run lockfile created next to the
state DB (`<state_db>.lock`). A second instance started while one is active
prints one clear line naming the holder (pid, mode, start time) and the lock
path, and exits with code **2** without doing any work. Exit codes: `0` =
every attempted category completed (or the offline action succeeded), `1` =
at least one category failed, `2` = the lock was held. A lock left behind by
a hard-killed run is auto-replaced once it is older than 7 days (a logged
warning names the holder); `--unlock` removes any lock immediately and exits
(operators' call — force-clears even a live one):

```bash
python gemma_dataset_harvester.py --unlock
```

**Operator recovery.** Dead-letter and policy-blocked rows
(`YIELD_EXHAUSTED` / `ERROR_EXHAUSTED` / `EMPTY_DATASET` / `LICENSE_BLOCKED`)
are skipped until the upstream version changes. One command re-qualifies a
dataset on the same version (idempotent, never deletes staging):

```bash
python gemma_dataset_harvester.py --list-deadletters
python gemma_dataset_harvester.py --recover org/dataset_id [--category python]
```

The schema-map cache (R-13) can outlive a verdict you want re-judged — a
cached rejection re-serves on version bumps with unchanged columns. Two
levers:

```bash
python gemma_dataset_harvester.py --clear-schema-cache [--dataset org/id] [--category python]
python gemma_dataset_harvester.py --config categories.yaml --no-schema-cache   # one run, reads bypassed, fresh verdicts still stored
```

License backfill for pre-R-8 NULL rows needs live Hub round-trips, so it is
deliberately not a CLI action: the `license` column populates naturally on
each row's next re-recording.

**Request tombstones (CA CONTRACT §9a).** All request state — the ask, the
protocol, the verdict, the outcome — lives in the Corpus Architect. The
harvester knows only that a request was received and is open: one
`request_tombstones` row (schema v11, exactly two columns: the CA request id
`REQ-YYYY-MM-DD-NNN` and its `opened_at` UTC stamp), forgotten once the CA
clears the work. Three levers: `--open-request` / `--clear-request` write the
tombstone (idempotent, malformed ids rejected before any DB work,
lock-guarded like `--recover`, and they never touch dataset state, staging,
the ledgers or the views); `--list-requests` is the read-only inventory and
works under a held lock:

```bash
python gemma_dataset_harvester.py --open-request REQ-2026-12-11-001
python gemma_dataset_harvester.py --list-requests
python gemma_dataset_harvester.py --clear-request REQ-2026-12-11-001
```

**One action lever per invocation (LEVER-GUARD-1).** The action levers —
`--revise`, `--recover`, `--clear-schema-cache`, `--list-deadletters`,
`--open-request`, `--clear-request`, `--list-requests`, `--unlock`,
`--export-check`, `--decide-license`, `--decide-split-role`,
`--retire-source`, `--defer-source`, the **bare** `--duplicate-report`
audit (with a PATH the flag is `--defer-source`'s input, not an action),
and the DBF-G4 release levers `--release-build SPEC_JSON` /
`--release-gate SPEC_JSON` (frozen-subset package builder and the
whole-view release gate — both self-contained, no `--config` read;
`--release-build` builds the package and then gates it, `--release-gate`
verifies an existing package read-only; exit 3 means the gate blocked
the release, see
`handoffs/DBF-G4-RELEASE-GATE_operator_handoff.md`) —
are mutually exclusive: two of them in one invocation refuse with a loud
single-line error **before any work** (no config read, no lock, no DB
file), instead of one being silently dropped or silently co-fired. The
same pre-work guard refuses harvest knobs (`--workers`, `--timeout`,
`--no-schema-cache`, `--kaggle-config`, `--discovery-config`) with any
action lever, and refuses scoping/input modifiers the chosen action does
not consume (per the consumption map in `_lever_guard` — e.g. `--category`
with `--recover`/`--clear-schema-cache`/`--defer-source`, `--dataset` only
with `--clear-schema-cache`, the `--decision*` flags only with the two
decide levers). The "combine with nothing else" contract in the help text
is enforcement, not advice.

**Verifier spellings.** `verifier` accepts exactly the four science-flavored
spellings `python_ast_exec`, `java_static`, `sympy_symbolic`, `factual_qa`
(plus keyless configs defaulting per category). `sympy_symbolic` /
`factual_qa` map to the documented **passthrough** no-op (no checker exists
for those modalities in this pipeline); there is deliberately no literal
`none`/`passthrough` spelling — one accepted name per concept, so an internal
strategy name in config fails loudly with the accepted list. The resolved
strategy per category is visible in every harvest manifest summary
(`freshness_strategy`) alongside `max_chars`.

**Probe sentinel.** `qa_qc/probe_findings.py` reproduces the original audit's
13 defect probes. Default mode exits 0 only while every defect still
reproduces (the pre-remediation state) — never gate CI on that. The
regression sentinel inverts the assertion:

```bash
python qa_qc/probe_findings.py --expect-fixed   # exit 0 only if ALL 13 probes print INFO
```

CI runs exactly that. Console output is logging-based (`logging`, stdout
handler, bare messages) — byte-comparable to the former `print()` surface.

**Corpus encoding (L-5).** Record lines are written `ensure_ascii=False`;
readers split lines only on `\r\n`/`\r`/`\n`. Non-ASCII content lands as its
own UTF-8 bytes instead of six-character `\uXXXX` escapes, and a raw
U+2028/U+0085 inside content is one character to every reader. Content
hashes (split ownership, dedup) are of the record TEXT, not file bytes, so no
split assignment ever reshuffles. Migration note: corpora harvested by
pre-R-16 builds will byte-diff on re-materialization for non-ASCII records
(parsed content is identical); `harvested_datasets/` held no live data at the
change, so no migration was needed.

**License policy defaulting.** The license pair
(`license_allowlist` / `license_missing_policy`) is DEFAULT-BOTH: a config
omitting `license_missing_policy` runs permissively (datasets with no
published license proceed, marked with a `license_warning`) and now prints
one startup WARNING line so the default is visible instead of silent; a
present key never warns.

## License

Apache License 2.0 — see `LICENSE`. The `pyproject.toml` license field matches.
