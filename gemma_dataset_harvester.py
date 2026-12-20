"""
Gemma Local Dataset Harvester for NCM Specialist Roster.
- Fetches top-K downloaded, liked, and trending datasets per category from HuggingFace Hub.
- Tracks seen datasets & upstream SHA/last_modified in SQLite to skip repeats and catch updates.
- Uses a local Gemma model (OpenAI-compatible endpoint) to verify relevance and infer column mappings.
- Normalizes records into unified NCM schema: {domain, header, full_code, unit_tests, source_dataset, sha, harvested_at}.
- Hooks into dataset_freshness_auditor (if installed on PYTHONPATH) and writes leak-free train/eval splits.
- Split ownership is global per content (R-4): sha256(full_code) deterministically owns its
  train/eval split via a SQLite content index; exact duplicate content is skipped per category.
- Outputs are versioned (R-2): records stage per (dataset, sha) under
  <out>/<category>/staging/ and train/eval/quarantine.jsonl are compacted
  materializations of that staging set; re-harvesting at a new upstream sha
  purges superseded staging so stale-version rows cannot persist.
- Retry/backoff state machine (R-5): transient failures (GEMMA_ERROR/
  LOAD_ERROR) retry with exponential backoff and dead-letter to
  ERROR_EXHAUSTED after MAX_ERROR_ATTEMPTS consecutive failures; EMPTY_DATASET
  is stable until the upstream (sha, last_modified) pair changes; status is
  always a short bounded code (detail lives in schema_json, never status).
- Freshness checking is AST-based in the built-in detector (R-7):
  deprecation detection walks the parsed code, so docstring/string/comment
  mentions of deprecated APIs never quarantine; one shared
  DEPRECATED_SYMBOLS list drives BOTH the built-in detector and the
  external dataset_freshness_auditor hook (the hook's own behavior is
  delegated and unverified here — the built-in path is the pinned one).
- License compliance (R-8): discovery requests cardData so each dataset's
  upstream license is captured into the state DB (`license` column, schema
  v4) and exposed via dataset_row; `license_allowlist` (fnmatch patterns,
  case-insensitive) plus `license_missing_policy` (allow|block) gate each
  candidate BEFORE any stream-open or LLM call — a disallowed license, or
  an unpublished one under policy=block, records the terminal
  LICENSE_BLOCKED status without consuming the retry streak.
- Run hardening & observability (R-9): run() validates categories.yaml
  (required keys with types; every error names the exact key path) and
  resolves --category BEFORE any state-DB/network work; a missing PyYAML
  raises a clear RuntimeError instead of AttributeError on None; one
  failing category is recorded in the manifest and isolated instead of
  aborting the run; and harvest_manifest.json is rewritten ATOMICALLY
  after every attempted category — per-dataset entries (incl. license on
  harvested AND LICENSE_BLOCKED rows), per-run status counters over the
  frozen 11-status taxonomy, and family-scoped retention semantics — so
  it always reflects completed categories even if a later category (or
  the process itself) dies mid-run.
- Revision stage (R-6, H-2): quarantine is a WORK QUEUE, not a
  graveyard. `--revise` — a corpus-maintenance mode that runs AFTER /
  OUTSIDE the harvest loop, needs no Hub client and makes no LLM calls —
  drains the per-(dataset, sha) quarantine staging set: deterministic
  token-level codemods derived from the SAME DEPRECATED_SYMBOLS list as
  the R-7 detector rewrite each record's full_code (strings/comments/
  formatting untouched), every candidate is re-audited through
  check_freshness, and survivors re-enter the corpus as a FRESH WRITE
  (revised code is new content -> new sha256 -> the normal R-4
  claim/split-ownership path; revised.jsonl is the materialized view of
  reintegrated records). Still-stale records keep their queue slot with
  a bounded revision_attempted marker: one pass per run, no attempt-
  counter schema. Each touched dataset's state row is re-recorded as
  HARVESTED (records_saved = present-in-corpus incl. revised), which
  resets the R-5 shared failure streak.
- Discovery & streaming robustness (R-12): every per-rank-source
  list_datasets failure (auth, 429, network, expand contract) is
  recorded as a bounded "source: Type: message" entry in the category
  summary's discovery_errors list instead of the pre-R-12 silent
  swallow, and a category where ALL THREE sources failed aborts loudly
  (run() records the category-level error, exits nonzero); a source
  answering with zero results is a SUCCESS, never an error. The preview
  stream is closed/discarded BEFORE the blocking Gemma call and a FRESH
  stream is opened for the bulk pass (HF HTTP-range streams must not
  idle across the LLM call); the bulk scan tracks rows_scanned
  (examined rows, dropped ones included) and flags TRUNCATED in
  schema_json + the manifest's per-dataset entry when the row cap —
  not the dataset — bound the scan below max_samples_per_dataset.
  TRUNCATED is INFORMATIONAL: a signal, never a 12th status (taxonomy
  frozen at 11), and it changes no re-eligibility semantics.
- Schema-map cache (R-13, Opt-1): validated schema maps persist in the
  state DB (schema_map_cache table, schema v5) keyed by (category,
  dataset_id, sorted preview-column union) — deliberately NOT by the
  upstream sha/last_modified, so a version bump with unchanged column
  names reuses the cached verdict and makes ZERO LLM calls (the R-5
  sha-driven eligibility and the R-3 harvest-site re-validation stay
  authoritative for everything column names do not determine). Every
  rehydrated entry passes back through the SAME parse_schema_map strict
  choke point against the live preview keys: a row that FAILS the choke
  point (hallucinated column, non-coercible boolean, torn JSON) is a
  MISS, refreshed via the LLM and overwritten; a row the choke point
  COERCES (string booleans, extra keys) is normalized exactly as an
  LLM reply would be (R-1 leniency) — non-canonical bytes never reach
  the pipeline. BOTH verdicts are cached (rejections are the expensive
  steady-state waste).
  The R-12 pipeline shape is untouched: preview stream closed before
  the (cache-or-LLM) verdict, fresh bulk stream opened after it; the
  category summary carries bounded schema_cache_hits/misses scalars
  (the manifest's "0 LLM calls on unchanged columns" evidence).
- Per-category config wiring (R-11, M-2 closed): every categories.yaml
  key is read by code. `seq_len` derives each category's record-size
  budget — max_chars = seq_len * 4 clamped to [200, 8000]
  (derive_max_chars). Operator impact, per case: (i) a config
  OMITTING the key defaults to DEFAULT_SEQ_LEN = 300 -> budget 1200,
  the pre-R-11 universal value — that parity holds for KEYLESS
  configs only. (ii) The SHIPPED categories.yaml sets `seq_len: 256`
  on all seven categories -> effective budget 1024, so targets of
  1025-1200 chars (and header+target above 1024 * 1.5 = 1536,
  normalize_row's secondary threshold — the GENERIC paired-Q&A path;
  the python raw-code path budgets each SLICED function's full_code
  against max_chars alone, no secondary threshold) that the old
  1200 budget kept
  are now DROPPED — a deliberate corpus-shape tightening to the
  256-token training length, not a compatibility no-op. (iii)
  Per-category values between the documented floor (seq_len 50 ->
  200 chars) and cap (seq_len 2000 -> 8000 chars) are taken verbatim.
  `verifier` selects the freshness strategy through the R-7 seam
  (python_ast_exec -> the python AST check, java_static -> java,
  sympy_symbolic / factual_qa -> passthrough = (True, []), never
  quarantined — these modalities have no checker in this pipeline; the
  passthrough is the explicitly documented no-op; python_io_exec -> the
  EXEC-1B bounded I/O-harness executor, OPT-IN only: io_pairs payloads
  execute against full_code in a scrubbed per-record subprocess behind a
  static AST pre-gate — a blast-radius limitation, NOT a security
  boundary (owner-accepted v1 posture 2026-12-12, pilot-first rail);
  no category routes to it by default); unknown values are
  loud ConfigErrors listing the accepted spellings. validate_config
  enforces the FULL schema (the CONFIG_* registries): unknown keys
  anywhere are rejected — a typo'd key can no longer sit silently
  inert, which was exactly the M-2 failure mode — and the license pair
  is unified DEFAULT-BOTH (missing -> module defaults, which the
  shipped yaml mirrors; present -> checked; explicitly-empty allowlist
  stays a hard error).
- Parallel discovery & schema mapping (R-14, Opt-5): the per-candidate
  work inside harvest_category is PHASED so the two blocking
  per-dataset steps — the preview stream and, on a schema-cache miss,
  the Gemma call — run concurrently on a bounded ThreadPoolExecutor
  (--workers N; 1 = the exactly-serial inline baseline, the default).
  The thread-safety contract is explicit: pool workers do preview
  fetch + Gemma HTTP + parse_schema_map ONLY (no state-DB handle —
  HarvesterStateDB.conn is check_same_thread=True; no
  FRESHNESS_STRATEGIES read; no summary mutation; no print); the
  COORDINATOR thread owns every DB call, every staging write/purge/
  compaction, every counter, and every check_freshness call (the R-11
  strategy table was wired once at run()-entry before any pool
  started). Determinism is by construction, not by sorting after the
  fact: discovery merges rank sources in fixed RANK_SOURCES order
  regardless of completion order, every phase consumes results in
  candidate order, row loops (and therefore content-claim attribution
  and staging order) run in candidate order on the coordinator, and
  compaction enumerates staging sorted (R-2/R-4). The cross-dataset
  record_result call order is phase-grouped (all EMPTY_DATASET/LOAD_
  ERROR recordings precede the first HARVESTED) — observably
  equivalent: rows are keyed (dataset_id, category), attempt streaks
  are per-dataset sequences, and the manifest reads rows ORDER BY
  dataset_id. Per-category harvest/compaction stays SEQUENTIAL (the
  L-8/R-6 ruling: concurrency there degenerates to wasted work — and
  compaction already costs O(corpus)x2 per category per run, carried
  R-2/R-12); revise_category is untouched and single-threaded. The
  multi-PROCESS concurrent-run guard (two simultaneous run() instances
  interleaving staging writes) is NOT introduced by threads within one
  process and remains R-16's lockfile item. --timeout sets the
  per-call HTTP timeout for every Gemma call (default 60, the
  pre-R-14 hardcoded value) — applied as urlopen's
  PER-SOCKET-OPERATION bound (the connect and each individual read),
  NOT a call-level wall-clock deadline: a stalled endpoint (sends
  nothing) errors at the bound, while an endpoint that keeps
  trickling bytes within each bound can hold a single call open past
  it, so no fixed multiple of the timeout covers one verdict (the
  repair retry gets its own equal per-operation budget); a timed-out
  call records a transient GEMMA_ERROR through the untouched R-5
  backoff matrix. Both flags are CLI-only —
  categories.yaml is untouched (adding keys there would break the
  R-11 read-coverage contract) — and both are recorded in the harvest
  manifest's run header.
- Pinned Kaggle reads (KAGGLE-2): a second DatasetSource behind the
  KAGGLE-1 provider seam. A dataset is ingested ONLY when it is named
  EXPLICITLY in an optional pin file (--kaggle-config PATH, YAML:
  category -> [{dataset, version, file, license?}, ...]) — owner/dataset
  plus a specific version plus a specific file, so every read is
  deterministic and reviewable; there is deliberately NO catalog search,
  no competition data, no private datasets, no notebook outputs. The
  identity written to state/staging/provenance is the provider-qualified
  key ("kaggle:owner/dataset" via qualified_dataset_key), so a Kaggle
  handle can never collide with an HF id; HF ids stay raw. open_stream
  downloads through the OPTIONAL kagglehub dependency (guarded import;
  versioned handle "owner/dataset/versions/<n>") into a bounded cache
  keyed by dataset+version+file, streams CSV/JSONL/Parquet rows, and
  records truthful pin evidence (pinned=True only when the exact
  configured version+file were used). The provenance sidecar gains
  ADDITIVE provider fields for non-HF acquisitions only (provider,
  source_version, source_file, source_checksum, source_url,
  declared_license) — PROVENANCE_SCHEMA_VERSION is unchanged and HF
  sidecars keep the exact pre-KAGGLE-2 key set. Dependency/auth/access/
  format failures surface through the existing LOAD_ERROR family and
  backoff (no 12th status); a missing kagglehub is a clear per-dataset
  LOAD_ERROR, never a crash.
- Ops baseline (R-16, L-1..L-5 + L-8): every console line rides ONE
  module logger whose stdout handler run() installs — library paths
  emit nothing except harvest_category's single LIVE-4 zero-candidate
  WARNING (coordinator-thread only, emitted after fetch_top_datasets's
  discovery pool has joined and before the row-loop pools exist; no
  worker thread ever logs, so the R-14 coordinator/worker print-safety
  contract is preserved), and
  bounded exception text is newline-sanitized before it can reach a
  console line, summary, or the manifest (a crafted server body can
  no longer fake console lines). Record lines are written
  ensure_ascii=False (L-5) PAIRED with newline-exact readers (re-
  split on \r\n/\r/\n ONLY) — a raw U+2028/U+0085 inside full_code is
  one character in the file and one record to every reader, never a
  splitlines() mid-record shred; content hashes are of the TEXT, so
  no split ever reshuffles. The whole run — harvest, --revise, and
  every mutating recovery action — holds a run lockfile next to the
  state DB: a second instance exits with a clear line naming the
  holder and code 2 before doing any work; stale locks are replaced
  past a 7-day age and --unlock is the force lever. Operator
  recovery is CLI-ified (--recover DATASET re-qualifies dead-letter
  rows; --clear-schema-cache / --no-schema-cache are the R-13
  re-judge levers; --list-deadletters inventories). Crash-torn .tmp
  files are swept at category start (staging classes and the
  manifest's own temp). parse_schema_map caps the `reason` string
  (500 chars) before it can reach a cache row, and the harvest
  summary gains per-category max_chars + freshness_strategy scalars
  (the G4 passthrough-visibility closure). HARVESTER_VERSION is
  0.9.0-live7 (LIVE-1 fence stripping; LIVE-3 first-fenced-block
  extraction when prose precedes it; LIVE-4 zero-candidate discovery
  warning + the DOC-2 quarantine-semantics manifest note; NEAR-2
  canonical-content split ownership — formatting variants of the same
  code share their first-seen owner's split, closing the measured
  cross-split near-duplicate leak without deleting any record; the
  canonical key's non-Python fallback is interpreter-stable — a
  non-whitespace tokenize.ERRORTOKEN routes to the fallback like the
  exception path, because Python 3.11 yields ERRORTOKENs where 3.12+
  raises; LIVE-5 split/config fallback — a stream-open failure saying
  "Bad split" or "Config name is missing" is retried from the
  dataset's first available split/config (metadata via
  get_dataset_split_names / get_dataset_config_names, at most one
  retry per class, three opens total) instead of load-erroring a
  readable dataset, and the resolved choice is recorded on the
  accepted-verdict and EMPTY_DATASET schema_json as an INFORMATIONAL
  signal ("split" always, "config" only when chosen — never a status,
  never on LOAD_ERROR, whose error detail stands)).
- Source retirement (SRC-RETIRE-1, operator ruling 2026-12-04, promotion
  review): --retire-source DATASET --retire-note RATIONALE --retired-by
  IDENTITY [--category CAT] is the exclusion lever the export surface
  lacked: it removes every row of (dataset, category) from the category's
  materialized train/eval views (atomic temp+rename rewrite, surviving
  lines byte-for-byte verbatim including their own terminators) and
  records the retirement in the retired_sources ledger (schema v9; the
  revision current at retirement, rows removed per view, identity,
  rationale, UTC timestamp). Staging files, sidecars and the quarantine
  view are NOT touched (the --recover preserve-staging discipline); the
  gate report gains a retired_sources section so a subsequent
  --export-check shows the exclusion with its rationale and the retired
  dataset is no longer a contributor (verdicts are per contributor found
  IN the views — zero view rows means zero contributions). Offline,
  lock-guarded (mode "retire-source"), idempotent (a re-retirement
  removes 0 rows and leaves its ledger row untouched); exits after the
  action, composable with nothing else.
 - Deferral (DEFER-UNVERIFIED-1, operator ruling 2026-12-05, promotion
  review): --defer-source DATASET --defer-note RATIONALE --deferred-by
  IDENTITY [--category CAT] [--duplicate-report PATH] is the RECOVERABLE
  counterpart of the retirement lever: instead of a permanent exclusion
  it MOVES every (dataset, category) view row out of the release train
  into a preserved archive at
  <output_dir>/<category>/deferred/<slug>@<sha>__<stamp>.jsonl (train
  then eval, file order, raw content+terminator bytes; every surviving
  view line stays byte-for-byte verbatim, same filter as --retire-source)
  and records a pending-verification entry in the deferred_sources ledger
  (schema v10) plus an archive provenance sidecar (per-view counts, the
  removed view/line map, archive sha256/bytes, the optional DUP-CHECK-1
  duplicate profile, identity, note, UTC, status, an empty
  verification_attempts list, deferral_history). Staging, sidecars,
  quarantine, revised and the state rows are untouched; a fully-deferred
  view is emptied, never deleted. The next --export-check no longer
  counts the dataset (no view rows) and surfaces the deferral in a
  top-level deferred_sources section. Offline, lock-guarded (mode
  "defer-source"), idempotent (a re-deferral is a 0-row no-op; rows
  later re-materialized produce a NEW archive, update the ledger and
  keep the old one); exits after the action, composable with nothing
  else except its own flags.
"""

import argparse
import ast
import csv
import fnmatch
import hashlib
import inspect
import io
import json
import logging
import os
import re
import shutil
import sqlite3
import subprocess
import sys
import tempfile
import tokenize
import urllib.request
import uuid
import warnings
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any, Callable, Dict, Iterable, Iterator, List, Optional, Protocol, Tuple, Union

try:
    import yaml
except ImportError:
    yaml = None

try:
    from datasets import load_dataset as hf_load_dataset
except ImportError:
    hf_load_dataset = None

# LIVE-5 (live/LIVE_RUN_NOTES.md 2026-11-30 finding "Bad split", 92 QA
# datasets lost): split/config METADATA seams from the same optional
# `datasets` package, consulted only AFTER a stream-open has failed.
# Guarded by `except Exception` — deliberately broader than the
# ImportError guard above — because a broken/partial `datasets`
# install can raise from the import machinery in ways ImportError does
# not cover; a missing seam degrades the LIVE-5 fallback to the exact
# pre-LIVE-5 behavior (the original LOAD_ERROR stands). Module-level
# names so the test suite can monkeypatch them (`datasets` may be
# installed in the test environment; the LIVE-5 tests monkeypatch both
# seams, so no test reaches the network).
try:
    from datasets import get_dataset_split_names as hf_get_dataset_split_names
    from datasets import get_dataset_config_names as hf_get_dataset_config_names
except Exception:
    hf_get_dataset_split_names = None
    hf_get_dataset_config_names = None

try:
    from huggingface_hub import HfApi
except ImportError:
    HfApi = None

# R-12 (carried R-8 audit): the hub exception class for the server-side
# HTTP-400 that list_datasets answers to an unsupported `expand` option
# (live-verified 2026-11-27 on hub 1.33.0: expand=["license"] -> 400
# "Invalid option: expected one of ... cardData ..."). Guarded exactly
# like HfApi above: older hub lines without huggingface_hub.errors (and
# hub-less test environments) run without it, and the expand-fallback
# predicate below degrades to TypeError + duck-typed status checks.
try:
    from huggingface_hub.errors import BadRequestError as _HubBadRequestError
except ImportError:
    _HubBadRequestError = None

# Optional hook into your existing dataset_freshness_auditor package
try:
    from dataset_freshness_auditor.scripts.audit_and_revise import audit_python_record
    from dataset_freshness_auditor.scripts.multilang_auditors import audit_java_record
    HAS_FRESHNESS_AUDITOR = True
except ImportError:
    HAS_FRESHNESS_AUDITOR = False

# R-6 (H-2): optional REVISION entry point from the same external
# package, kept in a SEPARATE try-block from the audit imports above —
# a package version that lacks revise_python_record must not lose the
# auditor hook (a combined import would turn a missing symbol into
# ImportError and silently disable freshness auditing too). The symbol
# is used IN PREFERENCE to the built-in codemods when both
# HAS_FRESHNESS_AUDITOR and importability hold; its actual behavior is
# delegated and unverified here (the package is not installed in this
# environment; R-15 owns the green-with-auditor test matrix).
try:
    from dataset_freshness_auditor.scripts.audit_and_revise import revise_python_record
except ImportError:
    revise_python_record = None


GEMMA_SCHEMA_PROMPT = """You are a dataset curation engineer preparing training data for a small Next-Concept Modeling (NCM) specialist.
Inspect the HuggingFace dataset metadata and 3 sample rows below.

Determine:
1. Whether this dataset is genuinely relevant and usable text/code/Q&A for the target category (reject image-only, audio-only, or spam datasets).
2. Which columns map to:
   - `header_col`: prompt, question, instruction, or function signature/docstring
   - `target_col`: code, answer, solution, or full text
   - `test_col`: optional unit tests column (or null if none)
   - `is_raw_code_file`: true if `target_col` contains full multi-function source files that need AST slicing, else false.

Return strictly valid JSON:
{
  "accept": true/false,
  "reason": "short explanation",
  "header_col": "column_name_or_null",
  "target_col": "column_name_or_null",
  "test_col": "column_name_or_null",
  "is_raw_code_file": true/false
}
"""


class SchemaMapError(Exception):
    """Raised when the LLM's schema-map reply cannot be parsed or fails strict validation."""


_NULLISH_COLUMN_STRINGS = ("null", "none", "")

# R-16 (carried R-13 audit): storage cap for the schema map's one
# unbounded field. `reason` is free LLM text; a pathological reply
# (e.g. a 200k-char reason) otherwise survives store -> lookup ->
# re-parse verbatim into the schema_map_cache row AND every schema_json
# recording. 500 matches the established error_detail/license bounds;
# canonical maps are far shorter, so real verdicts are untouched.
_REASON_MAX_CHARS = 500


def _coerce_llm_bool(value: Any, field: str) -> bool:
    """Strictly coerce an LLM boolean field; raises SchemaMapError on anything else."""
    if isinstance(value, bool):
        return value
    if isinstance(value, str):
        lowered = value.strip().lower()
        if lowered == "true":
            return True
        if lowered == "false":
            return False
    raise SchemaMapError(f"field '{field}' must be boolean true/false, got {value!r}")


def _coerce_llm_bool_lenient(value: Any, default: bool = False) -> bool:
    """Defensive (never-raising) boolean coercion for raw untrusted schema dicts."""
    try:
        return _coerce_llm_bool(value, "<lenient>")
    except SchemaMapError:
        return default


def _coerce_llm_column(value: Any, field: str, columns: Optional[set]) -> Optional[str]:
    """Strictly coerce a column-name field; 'null'/'none'/'' -> None; validates existence."""
    if value is None:
        return None
    if not isinstance(value, str):
        raise SchemaMapError(f"field '{field}' must be a column name string or null, got {value!r}")
    name = value.strip()
    if name.lower() in _NULLISH_COLUMN_STRINGS:
        return None
    if columns is not None and name not in columns:
        available = ", ".join(sorted(columns)) or "<none>"
        raise SchemaMapError(
            f"field '{field}' references column '{name}' not present in the dataset rows (available: {available})"
        )
    return name


def _coerce_llm_column_lenient(value: Any) -> Optional[str]:
    """Defensive (never-raising) column coercion: 'null'/'none'/'' -> None, non-strings -> None."""
    if isinstance(value, str):
        name = value.strip()
        if name.lower() in _NULLISH_COLUMN_STRINGS:
            return None
        return name or None
    return None


def _strip_code_fences(text: str) -> str:
    """Strips a leading ``` / ```json fence and its closing ``` fence, if present."""
    trimmed = text.strip()
    if not trimmed.startswith("```"):
        return text
    first_newline = trimmed.find("\n")
    if first_newline == -1:
        return text
    body = trimmed[first_newline + 1:]
    stripped = body.rstrip()
    if stripped.endswith("```"):
        body = stripped[: stripped.rfind("```")]
    return body


def _extract_first_json_object(text: str) -> str:
    """Extracts the first balanced {...} object from text (string/escape aware)."""
    start = text.find("{")
    if start == -1:
        raise SchemaMapError("reply contains no JSON object")
    depth = 0
    in_string = False
    escaped = False
    for idx in range(start, len(text)):
        ch = text[idx]
        if in_string:
            if escaped:
                escaped = False
            elif ch == "\\":
                escaped = True
            elif ch == '"':
                in_string = False
        elif ch == '"':
            in_string = True
        elif ch == "{":
            depth += 1
        elif ch == "}":
            depth -= 1
            if depth == 0:
                return text[start : idx + 1]
    raise SchemaMapError("reply contains an unbalanced JSON object")


def parse_schema_map(raw: Any, preview_columns: Optional[Iterable[str]]) -> Dict[str, Any]:
    """
    Single choke point for parsing/validating a Gemma schema-map reply.

    Handles markdown fences (```json ... ``` and bare ``` ... ```), surrounding
    prose, stringified booleans ("true"/"false"), "null" column strings, and
    hallucinated column names (validated against `preview_columns`, the union of
    keys across the sample rows). Returns a canonical map with literal types;
    raises SchemaMapError with a concrete bounded message on any violation.

    R-13 (carried R-1 directive): `preview_columns` is a REQUIRED positional
    argument with NO default — every schema-map source, LLM reply and cache
    rehydration alike, must hand in the live preview-row key union, so no
    caller can silently skip hallucinated-column existence validation.
    Explicit None remains available for direct unit probes of the
    no-validation branch (qa_qc/reports/R-1_iter1_checks.py); no production
    caller passes it, and no default exists to fall back to.
    """
    columns = set(preview_columns) if preview_columns is not None else None

    mapping: Any
    if isinstance(raw, bytes):
        raw = raw.decode("utf-8", errors="replace")
    if isinstance(raw, str):
        payload = _extract_first_json_object(_strip_code_fences(raw))
        try:
            mapping = json.loads(payload)
        except json.JSONDecodeError as exc:
            raise SchemaMapError(f"reply is not valid JSON: {exc}") from exc
    else:
        mapping = raw

    if not isinstance(mapping, dict):
        raise SchemaMapError(f"reply must be a JSON object, got {type(mapping).__name__}")

    if "accept" not in mapping:
        raise SchemaMapError("required field 'accept' is missing")

    accept = _coerce_llm_bool(mapping["accept"], "accept")
    is_raw_code_file = _coerce_llm_bool(mapping.get("is_raw_code_file", False), "is_raw_code_file")

    header_col = _coerce_llm_column(mapping.get("header_col"), "header_col", columns)
    target_col = _coerce_llm_column(mapping.get("target_col"), "target_col", columns)
    test_col = _coerce_llm_column(mapping.get("test_col"), "test_col", columns)

    if accept and target_col is None:
        raise SchemaMapError("field 'target_col' is required when accept is true")

    reason = mapping.get("reason", "")
    if reason is None:
        reason = ""
    elif not isinstance(reason, str):
        reason = str(reason)
    # R-16 (carried R-13): bound the stored map — see _REASON_MAX_CHARS.
    # The cap applies to every schema-map source (LLM reply and cache
    # rehydration alike): parse_schema_map is the single choke point, so
    # a truncated reason is canonical before it can reach the cache or
    # a state row. The ellipsis marker keeps the truncation visible.
    if len(reason) > _REASON_MAX_CHARS:
        reason = reason[:_REASON_MAX_CHARS] + "...[truncated]"

    return {
        "accept": accept,
        "reason": reason,
        "header_col": header_col,
        "target_col": target_col,
        "test_col": test_col,
        "is_raw_code_file": is_raw_code_file,
    }


# ---------------------------------------------------------------------------
# Status taxonomy for harvested_datasets.status (R-3, extended by R-5).
#
# M-6 discipline: status is ALWAYS a short bounded code (<= 64 chars, never
# raw exception text). record_result normalizes suffixed statuses
# ("LOAD_ERROR: <detail>") to the base code and routes the suffix into
# schema_json.error_detail. Full detail belongs in schema_json, not status.
#
# Eligibility families under needs_harvest (R-5 state machine):
#
#   TERMINAL — skipped while the upstream (sha, last_modified) pair is
#   unchanged; a version change re-enables and resets the streak:
#     HARVESTED          records_saved > 0 (ratified "present in corpus"
#                        semantics, incl. idempotent self-presence rewrites).
#     HARVESTED_DUP_ONLY accepted and healthy, but every yielded record was
#                        an exact duplicate of content already in the corpus
#                        (nothing new staged, nothing quarantined). Split out
#                        from HARVESTED_EMPTY (carried R-4) so healthy
#                        all-duplicate datasets do not wear the zero-yield
#                        cap. Content is in the corpus via its first owner.
#     REJECTED_BY_GEMMA  Gemma rejected the dataset.
#     LICENSE_BLOCKED    R-8 policy gate: the dataset's upstream license
#                        matched no license_allowlist pattern, or no
#                        license is published and license_missing_policy
#                        is "block". Skips pre-stream/pre-LLM. A policy
#                        decision, not a failure: it never consumes the
#                        attempts streak and, like every non-failure
#                        outcome, resets it.
#     YIELD_EXHAUSTED    zero-yield dead-letter: MAX_ZERO_YIELD_ATTEMPTS
#                        consecutive failures of the count-capped family.
#     ERROR_EXHAUSTED    transient-error dead-letter: MAX_ERROR_ATTEMPTS
#                        consecutive failures of the backoff family.
#
#   VERSION-STABLE — skipped until the (sha, last_modified) pair changes,
#   regardless of elapsed time:
#     EMPTY_DATASET      the stream for THIS revision produced no preview
#                        rows. An empty stream is a property of the revision
#                        (deterministic per version), not a transient fault,
#                        so no retry timer applies (R-5 task row:
#                        "EMPTY_DATASET stable-until-sha-change").
#
#   COUNT-CAPPED — immediately re-eligible between attempts (no timer: the
#   failures are deterministic given (version, LLM output), so a delay adds
#   nothing; the streak cap bounds total attempts):
#     HARVESTED_EMPTY    accepted but zero corpus records staged. Three
#                        causes: (1) every row dropped by normalize_row
#                        filters (oversize/empty target), (2) every yielded
#                        record routed to quarantine (freshness failures —
#                        the R-6 revision work queue), (3) a version bump
#                        whose new revision yields zero rows (the ratified
#                        revise-to-latest purge drops the old version's
#                        staging; the corpus contribution drops to zero).
#                        The pre-R-5 fourth cause, all-duplicate, is now
#                        recorded as HARVESTED_DUP_ONLY.
#     SCHEMA_INVALID     schema map unusable (R-1 parse rejection or
#                        harvest-site re-validation failure). Same family
#                        and cap as HARVESTED_EMPTY.
#
#   BACKOFF — re-attempted only once next_eligible_at passes:
#     GEMMA_ERROR        LLM endpoint/transport failure (transient).
#     LOAD_ERROR         dataset stream failed to open (transient).
#
# Retry bookkeeping (R-5, resolving the carried R-3/R-4 question):
#   `attempts` is ONE global consecutive-failure streak per
#   (dataset, category) against the current (sha, last_modified) pair — NOT
#   per-status counters. Every retryable failure recording (either family,
#   plus EMPTY_DATASET) increments it; a version change or any non-failure
#   outcome (HARVESTED / HARVESTED_DUP_ONLY / REJECTED_BY_GEMMA /
#   LICENSE_BLOCKED) resets it to 0. The family of the LATEST recording
#   picks the escalation target: a
#   zero-yield recording escalates to YIELD_EXHAUSTED at
#   MAX_ZERO_YIELD_ATTEMPTS; a transient-error recording escalates to
#   ERROR_EXHAUSTED at MAX_ERROR_ATTEMPTS. Sharing one streak means a
#   dataset alternating error and zero-yield statuses cannot retry forever
#   (per-status counters would leave the total number of attempts
#   unbounded). The `attempts` column is therefore no longer write-only
#   state: it is the single gating counter for both caps (the old
#   double-encoding — gating only via status text — is retired).
#
#   `next_eligible_at` is set only by the backoff family:
#   now + min(ERROR_BACKOFF_BASE_SECONDS * 2**(attempts-1),
#   ERROR_BACKOFF_MAX_SECONDS); NULL for every other status. needs_harvest
#   returns False while now < next_eligible_at. Rows migrated from pre-R-5
#   databases carry NULL: such datasets are attempted once more, after
#   which the backoff engages normally.
#
# Operator recovery (carried R-3/R-5, CLI-ified at R-16): YIELD_EXHAUSTED
#   / ERROR_EXHAUSTED / EMPTY_DATASET / LICENSE_BLOCKED rows are skipped
#   until the upstream version changes. To force a re-attempt on the
#   SAME version, delete the row — recovery is idempotent and never
#   loses corpus content (deleting a row never deletes staging; the
#   next harvest re-runs the dataset, rewrites the current version's
#   staging, and compaction rebuilds the corpus from staging). The
#   R-16 CLI wraps the raw SQL:
#     python gemma_dataset_harvester.py --recover <dataset_id> [--category <cat>]
#   is exactly
#     DELETE FROM harvested_datasets WHERE dataset_id = ? AND category = ?;
#   and --list-deadletters inventories which rows qualify. R-13: an
#   upstream version change RE-ENABLES the dataset but does not
#   RE-JUDGE it — a cached schema verdict (rejection included)
#   re-serves for unchanged columns. To force a fresh LLM verdict,
#   also delete the schema-map cache row:
#     python gemma_dataset_harvester.py --clear-schema-cache [--dataset <id>] [--category <cat>]
#   is exactly
#     DELETE FROM schema_map_cache WHERE category = ? AND dataset_id = ?;
#   (scope-omitted forms delete every row in the resolved scope), and
#   --no-schema-cache re-judges WITHOUT deleting: one harvest run with
#   cache reads bypassed, fresh verdicts still stored.
#
# Dead-letter safety invariant (carried R-2), scoped per family: a
#   dead-lettered or skipped dataset never itself triggers a purge — the
#   only purge paths are (a) a COMPLETED row loop and (b)
#   _reconcile_staging_versions, which requires row status HARVESTED.
#   Retention of previous-version records is therefore family-scoped:
#   they are retained across pre-row-loop outcomes (LOAD_ERROR /
#   GEMMA_ERROR / EMPTY_DATASET / SCHEMA_INVALID / REJECTED_BY_GEMMA /
#   LICENSE_BLOCKED — all `continue` before the row loop) and across the
#   ERROR_EXHAUSTED
#   dead-letter (the transient-error family never completes a row loop,
#   so it never purges). They are NOT retained when the zero-yield
#   family completes a row loop that stages zero records: the superseded
#   version's staging is purged immediately (ratified R-2
#   revise-to-latest policy, pinned by
#   test_version_bump_to_zero_rows_purges_staging), so after a
#   HARVESTED_EMPTY on a version bump — and a fortiori after
#   YIELD_EXHAUSTED — that dataset's corpus contribution is zero.
#
# records_saved semantics (ratified R-4/R-5; carried R-8/R-9): the column
#   means "records of this dataset PRESENT IN THE CORPUS for its recorded
#   revision". It is > 0 only for HARVESTED (including idempotent
#   self-presence rewrites that re-stage surviving content after a version
#   bump). It stores 0 for HARVESTED_DUP_ONLY (every yielded record was an
#   exact duplicate of content already owned in this category) and 0 for
#   EVERY failure/policy recording — REJECTED_BY_GEMMA, LICENSE_BLOCKED,
#   GEMMA_ERROR, LOAD_ERROR, EMPTY_DATASET, SCHEMA_INVALID,
#   HARVESTED_EMPTY, YIELD_EXHAUSTED, ERROR_EXHAUSTED — EVEN WHEN the
#   corpus still physically holds that dataset's previous-version rows
#   (the retention invariant above). The R-9 manifest transcribes this
#   note and the retention policy into manifest fields
#   (records_saved_semantics / retention_policy) for downstream
#   consumers; train_rows/eval_rows in the category summaries count only
#   NEW rows staged this run and are deliberately different counters.
#
# Reintegration recording (R-6 revision stage, carried R-5 ruling): a
#   --revise pass that drains a dataset's quarantine records into the
#   corpus re-records that dataset via record_result with status
#   HARVESTED — records_saved = present-in-corpus INCLUDING the revised
#   records, quarantined = the dataset's remaining queue depth. HARVESTED
#   is a non-failure outcome, so the shared consecutive-failure streak
#   resets naturally: datasets sitting at HARVESTED_EMPTY attempts, or
#   dead-lettered at YIELD_EXHAUSTED by all-quarantine zero yields, are
#   self-healed by successful reintegration, with NO separate attempt
#   bookkeeping for revised records (the ruling explicitly forbids a
#   second bookkeeping layer). Only rows whose status was produced by a
#   COMPLETED ROW LOOP are re-recorded — HARVESTED / HARVESTED_DUP_ONLY /
#   HARVESTED_EMPTY / YIELD_EXHAUSTED. Pre-row-loop outcomes
#   (REJECTED_BY_GEMMA, LICENSE_BLOCKED, EMPTY_DATASET, SCHEMA_INVALID,
#   GEMMA_ERROR, LOAD_ERROR, ERROR_EXHAUSTED) keep their verdict: their
#   retained quarantine staging still drains physically (the corpus
#   gains the revised records), but overwriting e.g. an LLM rejection
#   with HARVESTED would fight the gate decision that made it — a
#   documented asymmetry, not an oversight.
#
# Deferred operator flag `purge_on_empty_harvest` (R-9 brief: document the
#   option, do NOT implement; auditor ruling: revisit only if corpus-loss
#   pain is reported): a config key that would make the zero-yield
#   family's completed-row-loop purge OPTIONAL — retain the previous
#   version's staging when a version bump yields zero records instead of
#   purging it per the ratified revise-to-latest policy. Deliberately
#   not implemented: retention consistency (no stale rows surviving
#   version bumps) is the harder invariant the R-2 layout guarantees,
#   and the purge events are already manifest-visible
#   (version_bump_purged_to_zero) so the trade-off is observable before
#   anyone reaches for a flag. Revisit with R-14/R-16 if operators report
#   corpus-loss pain.
# ---------------------------------------------------------------------------

TERMINAL_STATUSES = (
    "HARVESTED",
    "HARVESTED_DUP_ONLY",
    "REJECTED_BY_GEMMA",
    "LICENSE_BLOCKED",
    "YIELD_EXHAUSTED",
    "ERROR_EXHAUSTED",
)
# Count-capped family (R-3): immediately re-eligible, streak-capped.
ZERO_YIELD_STATUSES = ("HARVESTED_EMPTY", "SCHEMA_INVALID")
# Backoff family (R-5): transient failures, timer + dead-letter capped.
TRANSIENT_ERROR_STATUSES = ("GEMMA_ERROR", "LOAD_ERROR")
MAX_ZERO_YIELD_ATTEMPTS = 3
# R-5 retry policy for the backoff family: 6h, 12h, then capped at 24h; the
# 5th consecutive transient failure on one version dead-letters to
# ERROR_EXHAUSTED. Constants chosen so ERROR_BACKOFF_MAX_SECONDS binds
# before the dead-letter (no dead constant). Module-level constants only —
# config wiring is deliberately left to R-11 (categories.yaml carries no
# such keys today; reading keys absent from the config file is fine, but
# adding unread keys would violate the M-2 dead-config discipline).
MAX_ERROR_ATTEMPTS = 5
ERROR_BACKOFF_BASE_SECONDS = 6 * 3600
ERROR_BACKOFF_MAX_SECONDS = 24 * 3600

_KNOWN_STATUS_CODES = frozenset(
    TERMINAL_STATUSES + ZERO_YIELD_STATUSES + TRANSIENT_ERROR_STATUSES + ("EMPTY_DATASET",)
)

# R-2: state-DB schema version, mirrored into PRAGMA user_version at open.
# 0/1 = pre-R-2 (append-era outputs, ungated every-open presence backfill);
# 2 = versioned staging + compaction + user_version-gated one-shot migrations;
# 3 = R-5 retry/backoff (`next_eligible_at` column; `attempts` since R-3);
# 4 = R-8 license capture (`license` column, populated on every recording);
# 5 = R-13 schema-map cache (`schema_map_cache` table; CREATE TABLE IF NOT
#     EXISTS in HarvesterStateDB.__init__ doubles as the migration for
#     pre-R-13 databases);
# 6 = NEAR-2 canonical-content split ownership (`canonical_owner` table;
#     CREATE TABLE IF NOT EXISTS in HarvesterStateDB.__init__ doubles as
#     the migration for pre-NEAR-2 databases — the table starts empty and
#     compaction claims ownership on its first pass).
# 7 = P0-3 (remediation report 2026-12-02) export-gate decisions
#     (`license_decisions` table; CREATE TABLE IF NOT EXISTS doubles as
#     the migration for pre-P0-3 databases — the table starts empty and
#     the strict export gate treats every decision-less contributor as
#     un-resolved until reviewed).
# 8 = P0/P1 iteration 2 (audit P0P1-2026-12-02_iter1, F3) source split-
#     role review decisions (`split_role_decisions` table; CREATE TABLE
#     IF NOT EXISTS doubles as the migration — the table starts empty
#     and an unknown-role contributor (e.g. `filedata`) stays blocked
#     until a decision scoped to (dataset, split) is recorded. Deliber-
#     ately SEPARATE from `license_decisions`: a source split's training
#     eligibility and a contributor's license are distinct reviews).
# 9 = SRC-RETIRE-1 (operator ruling 2026-12-04, promotion review) source
#     retirement ledger (`retired_sources` table; the established
#     additive-table machinery carries the migration: CREATE TABLE IF NOT
#     EXISTS in HarvesterStateDB.__init__ doubles as the v8 -> v9 step,
#     an EXISTING database gains the empty ledger on open and user_ver-
#     sion bumps under the existing version gate, a FRESH one is created
#     at the current version — safe either way. The bump (rather than
#     holding the version) follows the v7/v8 precedent so a v9 schema is
#     recognizable from PRAGMA user_version alone).
# 10 = DEFER-UNVERIFIED-1 (operator ruling 2026-12-05, promotion review)
#     deferral ledger (`deferred_sources` table; the same additive-table
#     machinery carries the v9 -> v10 migration: CREATE TABLE IF NOT
#     EXISTS in HarvesterStateDB.__init__, user_version bumps under the
#     existing version gate — safe on existing and fresh databases).
# 11 = TOMB-1 (CA CONTRACT §9a, owner decision 2026-12-10) request
#     tombstones (`request_tombstones` table; the same additive-table
#     machinery carries the v10 -> v11 migration: CREATE TABLE IF NOT
#     EXISTS in HarvesterStateDB.__init__, user_version bumps under the
#     existing version gate — safe on existing and fresh databases). The
#     table is deliberately EXACTLY two columns (request_id, opened_at):
#     the harvester keeps open request ids and nothing else about the
#     request — the ask, protocol, verdict and outcome all live in the
#     Corpus Architect, so the schema is structurally incapable of
#     storing them (storage-layer enforcement of the ownership rule).
SCHEMA_VERSION = 11

# R-9: coarse code-state marker for the run manifest. Bumped per
# remediation task that changes observable behavior. R-16 -> "0.9.0-r16"
# (the twice-deferred bump, r10-era -> r13-era -> now, landed together
# with the r6:434 literal-pin move it was waiting on). LIVE-1 ->
# "0.9.0-live1" (fence stripping at the normalize_row input boundary).
# LIVE-3 -> "0.9.0-live3" (first-fenced-block extraction when prose
# precedes the block). LIVE-4 -> "0.9.0-live4" (zero-candidate discovery
# warning + the DOC-2 quarantine-semantics manifest note). NEAR-2 ->
# "0.9.0-live5" (canonical-content split ownership: formatting variants
# of the same code share their first-seen owner's split at compaction;
# no record deletion, no full_code/content-hash/schema change). NEAR-2
# iteration 3 -> "0.9.0-live6" (interpreter-stable canonical key: a
# non-whitespace tokenize.ERRORTOKEN routes to the whitespace-collapse
# fallback exactly like the exception path — Python 3.11's lenient
# tokenizer yields ERRORTOKENs where 3.12+ raises, which previously
# made the fallback contract version-dependent). LIVE-5 ->
# "0.9.0-live7" (split/config fallback on stream-open failure: a
# "Bad split" / "Config name is missing" dataset is retried from its
# first available split/config — at most one retry per class, three
# opens total — and the resolved choice rides the accepted-verdict and
# EMPTY_DATASET schema_json as an informational signal; LOAD_ERROR
# stands unchanged when no fallback resolves). LIVE-8 ->
# "0.9.0-live8" (P0/P1 remediation, report 2026-12-02: P0-1
# revision-pinned loader/seam calls + bulk-shape gate + provenance
# sidecars; P0-2 split-role policy — the fallback refuses holdout
# splits; P0-3 strict export gate (--export-check / --decide-license,
# schema v7); P1-5 stream failures isolated to the failing dataset;
# P1-7 composite schema-cache fingerprint (shape/feature types/model/
# prompt); java out of the production roster).
#
# Re-qualification truthfulness (LIVE-1 auditor commit-gate): this
# constant is consulted by NO eligibility path — needs_harvest() keys
# only on (sha, last_modified) + status; HARVESTER_VERSION appears only
# in the run/revise manifest writes. A version bump therefore
# re-qualifies nothing by itself:
#   - HARVESTED rows are version-stable (TERMINAL_STATUSES) and need the
#     documented --recover / DELETE-row owner step (live smoke:
#     iamtarun/python_code_instructions_18k_alpaca,
#     jtatman/python-code-dataset-500k).
#   - HARVESTED_EMPTY is COUNT-CAPPED (ZERO_YIELD_STATUSES) and already
#     re-eligible by construction (live smoke: flytech/python-codes-25k).
# LIVE-9 -> "0.9.0-live9" (audit P0P1-2026-12-02_iter1 F1/F2/F3: the
# strict export gate validates the views it reads (missing/unreadable/
# malformed/non-object/unusable-field records block independently of
# contributor verdicts), requires a pinned revision with validated
# matching provenance evidence (schema tag, dataset/revision/stream
# match, transformation fields, preview+bulk pin flags — an unpinned
# compatibility-loader acquisition is kept but BLOCKED from export),
# and requires a reviewed training-role decision for unknown source
# splits (holdout precedence enforced throughout, config overlap
# included; `split_role_decisions` ledger, schema v8).
# SRC-RETIRE-1 -> "0.9.0-live10" (operator ruling 2026-12-04, promotion
# review: the --retire-source exclusion lever — `retired_sources` ledger
# (schema v9), byte-verbatim atomic view-row removal, retired_sources
# section in the export-gate report; staging/sidecars/quarantine un-
# touched, idempotent, lock-guarded).
# DUP-CHECK-1 -> "0.9.0-live11" (read-only duplicate audit:
# --duplicate-report / --duplicate-threshold — exact_record / target /
# header / near classes per category, per source and across categories,
# written as a deterministic atomic duplicate_report.json; no state-DB
# open, no network/LLM, no corpus writes).
# DEFER-UNVERIFIED-1 -> "0.9.0-live12" (recoverable deferral lever:
# --defer-source / --defer-note / --deferred-by / --duplicate-report PATH
# — view rows move into a preserved per-category deferred/ archive with a
# provenance sidecar, a pending-verification deferred_sources ledger row
# (schema v10) and a report section carry the evidence; the export gate
# logic itself is unchanged).
# HARDEN-1 -> "0.9.0-live13" (exclusion-ledger durability at the
# materialization boundary: _compact_category now loads the
# retired_sources + deferred_sources (dataset, category) sets ONCE per
# compaction and drops those staging records BEFORE content dedup,
# canonical split ownership, presence-row building and the atomic view
# writes — a future harvest/revise pass can no longer re-materialize an
# excluded row; scope is (dataset, category), the ledgers are read-only
# to compaction, no schema change).
# HARDEN-2 -> "0.9.0-live14" (archive-first deferral ordering + crash
# recovery: _run_defer_source PLANS the view strips read-only
# (_plan_dataset_view_strip), writes the archive blob + provenance
# sidecar BEFORE rewriting the views, records the deferred_sources ledger
# row last, and a re-run rebuilds a missing ledger row from the orphan
# provenance after a strip-before-ledger crash — the deferral event can
# no longer be lost by a crash in the old views-first window; no schema
# change).
# TOMB-1 -> "0.9.0-tomb1" (CA CONTRACT §9a, owner decision 2026-12-10):
# the request tombstone — `request_tombstones` (schema v11, exactly two
# columns: request_id + opened_at) and the three operator levers
# --open-request / --clear-request / --list-requests. All request state
# lives in the Corpus Architect; the harvester knows only that a request
# was received and is open, and forgets it once the CA clears the work.
# No harvest-path change: the levers are standalone recovery-family
# actions (like --recover) and the harvest loop never reads or writes
# the tombstone table.
# EXEC-1A -> "0.9.0-exec1a" (owner decision 2026-12-12, EXEC-1 stage D):
# the test-payload classifier (classify_test_payload) and the per-dataset
# INFORMATIONAL census (sparse schema_json/manifest key
# test_payload_census). ZERO execution surface: static ast.literal_eval /
# ast.parse only, no record fields, no status, no re-eligibility change,
# no schema-version bump (SCHEMA_VERSION stays 11) — the census gives the
# Corpus Architect honest min_test_pass_rate evidence (CA HARVEST_HANDOFF
# §4.1 rule (c)) BEFORE stage B builds an executor.
# EXEC-1B -> "0.9.0-exec1b" (owner decision 2026-12-12, EXEC-1 stage B):
# the opt-in I/O-harness execution verifier — operator spelling
# python_io_exec -> registry key io_exec -> _freshness_io_exec. Bounded
# per-record subprocess execution of io_pairs payloads behind a static
# AST pre-gate; verdicts route through the EXISTING quarantine seam; the
# informational executed_test_stats schema_json/manifest key follows the
# census idiom. FRESHNESS_STRATEGIES defaults UNCHANGED (no category
# opts in by default); no record fields, no 12th status, no re-
# eligibility change, no schema-version bump (SCHEMA_VERSION stays 11).
# Blast-radius posture (subprocess + heuristic gate, NOT a security
# boundary) — see the EXEC-1B block above check_freshness.
# EXEC-1B-REFINE -> "0.9.0-exec1b1" (owner direction 2026-12-12, pilot
# findings F2+F5): the io_exec pre-gate import allowlist gains exactly
# time/operator/array (tkinter stays out — see the allowlist comment),
# and the static ast.parse / ast.literal_eval calls suppress their
# SyntaxWarning locally (console noise only, zero verdict change). No
# other behavior change; schema and harness budgets stay 11/exec1b.
# LEVER-GUARD-1 -> "0.9.0-guard1" (TOMB-1 auditor finding 2, owner
# direction 2026-12-12): the one-action lever guard in run()'s pre-work
# window (_lever_guard) — two or more ACTION levers, a harvest-mode
# knob with any action, or a scoping/input modifier the chosen action
# does not consume refuse with a bounded single-line ValueError before
# the config read, before any lock, before any DB file (the silent
# drop/compose class ends here; the "combine with nothing else" help
# prose is now enforced). Plus the FLAG-1/3 micro-fixes: the
# unsuppressed static ast sites are wrapped in the same local
# catch_warnings/SyntaxWarning-ignore idiom as the REFINE trio —
# _io_exec_parse_pairs' re-parse (iteration 1) and, closing the QAQC
# F1 finding under the owner option (a), the production-path parses
# slice_python_functions and _python_deprecation_reasons (iteration 2)
# — so the claim above holds for ALL SIX static sites, pinned by
# tests/test_static_ast_sites.py. The F2
# comment wording is precise. No other behavior change; schema stays 11.
# ID-LOCKSTEP-1 -> "0.9.0-idlock1" (TOMB-1 auditor finding 1, owner
# direction 2026-12-12, cross-repo lockstep with the Corpus Architect):
# _validate_request_id now enforces re.fullmatch instead of re.match, so
# a trailing-newline request id ("REQ-...\n") can no longer open a
# tombstone row DISTINCT from the plain id (Python's $ inside re.match
# accepts one trailing newline; a plain-id clear used to strand that
# row). The shared CA schema pattern keeps its ECMA-portable spelling;
# the CA documents the full-match contract and pins the jsonschema $
# artifact. No other behavior change; schema stays 11.
# EXEC-1B-BATCH -> "0.9.0-exec1b2" (owner decision 2026-12-14, EXEC-1B
# stage B iteration F4, design record
# handoffs/EXEC-1B-BATCH_design.md): the per-pair Python child spawn is
# replaced by a BATCHED IN-PROCESS DRIVER — ONE child per record runs
# every pair of that record (candidate.py + fixed driver.py +
# inputs.json in the per-record temp dir; JSONL protocol on the child's
# real stdout; expected outputs stay in the parent).
# EXEC1B_PAIR_TIMEOUT_SECONDS is REMOVED: the 10 s
# EXEC1B_RECORD_BUDGET_SECONDS is the sole bound (the zero-budget
# pre-spawn guard keeps its zero-writes/zero-spawns contract). Per-pair
# isolation via fresh globals + a fresh __builtins__ copy + redirected
# stdio + sys.argv = [candidate_path]; SystemExit and BaseException are
# caught per pair. The pre-gate gains _IO_EXEC_FORBIDDEN_ATTRS (the
# frame/introspection attribute names) for the co-residence residual.
# Verdict semantics, stats keys, schema, taxonomy: unchanged; schema
# stays 11.
# EXEC-1C -> "0.10.0-exec1c" (owner decision 2026-12-14 "WSL2 Ubuntu
# backend", design record handoffs/EXEC-1C_design.md): the OPT-IN
# strong-isolation execution backend SHIPS. GEMMA_EXEC1C_BACKEND
# (unset/empty/process -> unchanged v1 process spawn; wsl2 -> WSL2;
# unknown -> bounded RuntimeError, never a fallback) +
# GEMMA_EXEC1C_DISTRO (default Ubuntu) select it; a fail-closed
# preflight (bwrap --version + python3 resolution, cached per distro)
# refuses to run when the distro/bwrap/python is unavailable. The wsl2
# spawn: wsl.exe -d <distro> -e timeout --kill-after=1 <budget>s bwrap
# --unshare-all --die-with-parent --new-session --clearenv ... prlimit
# --as= --nproc= python -I -B /work/driver.py ... with /mnt/c, /home
# and the network invisible inside the sandbox; returncode 124/137
# maps to the timeout verdict. The v1 process backend stays
# byte-identical and remains the default.
# Still
# deliberately NOT a package version: pyproject owns packaging
# metadata; this marker names the code state that produced a corpus.
HARVESTER_VERSION = "0.10.0-exec1c"

# ---------------------------------------------------------------------------
# R-14 (Opt-5): parallel discovery + LLM schema mapping. Two knobs, both
# DELIBERATELY outside categories.yaml (CLI-only surface): adding config
# keys would break the R-11 read-coverage contract (every CONFIG_* registry
# key must appear in the shipped yaml and vice versa, pinned by
# tests/test_remediation_r11.py's grep-acceptance tests), so --workers /
# --timeout ride on run()'s argparse instead — zero yaml surface, zero
# registry churn.
#
# GEMMA_TIMEOUT_SECONDS: the per-call HTTP timeout for every Gemma
# chat-completion call. Semantics, stated honestly: the value reaches
# urlopen(timeout=...), i.e. the socket-level timeout, which bounds
# EACH individual socket operation (the connect and every read), NOT
# the call's total wall-clock. A stalled endpoint (nothing sent for
# the whole budget) raises TimeoutError at the bound — the pre-R-14
# behaviour this knob preserves (it was previously a hardcoded literal
# 60 at the urlopen site; hoisting it to a named default is
# behavior-identical and makes --timeout's default self-describing).
# An endpoint that keeps trickling bytes (every chunk within the
# budget) keeps ONE call open past the budget — the worst-case
# wall-clock is budget x (number of socket operations the endpoint
# takes), so NO fixed multiple of the timeout bounds a verdict. The
# repair retry (ask_gemma_schema_map's second call) gets its own
# EQUAL per-operation budget; no total deadline is imposed (that
# would require future-level abandonment, deliberately not
# implemented — see _run_jobs).
GEMMA_TIMEOUT_SECONDS = 60.0

# ---------------------------------------------------------------------------
# R-16 (L-4): logging migration. Every console line the harvester emits
# goes through ONE module logger; run() (and therefore main(), which only
# wraps run()) installs the console handler. Library paths
# (harvest_category, revise_category, fetch_top_datasets, ...) emit
# NOTHING — the sole, documented exception is harvest_category's LIVE-4
# zero-candidate WARNING: coordinator-thread only, emitted after
# fetch_top_datasets's discovery pool has already joined and before the
# row-loop pools exist (the row-loop phases own the workers), so the R-14
# coordinator/worker print-safety contract is preserved and strengthened:
# no worker thread ever logs, so the logging migration cannot smuggle a
# worker-side write.
#
# Console semantics are the pre-R-16 print() surface, deliberately: a
# single StreamHandler on sys.stdout with a bare "%(message)s"
# formatter, so every line is byte-identical to the print() era (the
# r12 partial-discovery WARNING line, the per-category Completed/
# Revised/FAILED lines, and the final manifest line — pinned by the
# existing capsys assertions, zero of which were adapted). The
# handler's stream is REBOUND to sys.stdout at every run()-entry:
# test harnesses swap sys.stdout per test (capsys), and a handler
# constructed once would keep writing into a dead stream object.
# propagate=False: an embedding application that configures the root
# logger must not receive a second copy of our console lines.
LOG = logging.getLogger("gemma_dataset_harvester")
LOG.propagate = False
_CONSOLE_LOG_HANDLER: Optional[logging.Handler] = None


def _configure_console_logging() -> None:
    """Installs (once) / rebinds (every run()) the stdout log handler."""
    global _CONSOLE_LOG_HANDLER
    if _CONSOLE_LOG_HANDLER is None:
        handler = logging.StreamHandler(sys.stdout)
        handler.setFormatter(logging.Formatter("%(message)s"))
        LOG.addHandler(handler)
        _CONSOLE_LOG_HANDLER = handler
    else:
        # capsys swaps the sys.stdout object per test; the handler keeps
        # the module-level reference, so rebind the stream every entry.
        _CONSOLE_LOG_HANDLER.stream = sys.stdout
    if LOG.level == logging.NOTSET or LOG.level > logging.INFO:
        LOG.setLevel(logging.INFO)

# DEFAULT_HARVEST_WORKERS = 1: the shipped default is EXACTLY the serial
# baseline. Parallelism is opt-in (--workers N). Rationale (documented
# deviation from the task sketch's "default 4?" musing): the library
# surface lets callers inject their own dataset_loader / HfApi doubles
# and every existing consumer was written against single-threaded
# execution; workers=1 executes every job INLINE on the coordinator
# thread (no pool, no threads — see _run_jobs). STICKY INHERITANCE,
# stated honestly (auditor R-14 iter-3 RC2): this constant only SEEDS
# the RUN_PARALLEL_SETTINGS seam below; run() is the seam's sole writer
# and rewrites it once per run()-entry, so a DIRECT caller of
# harvest_category / fetch_top_datasets that omits workers/llm_timeout
# inherits whatever the most recent run() in this process wrote there
# (--workers 4 in that run means workers=4 here too, until the next
# run()-entry) — pass the arguments explicitly to be independent of
# run() history. A fresh process, or one where run() has never been
# entered, resolves to this serial baseline. The >= 3x wall-clock
# acceptance is demonstrated with --workers 4 through the real run()
# machinery (tests/test_remediation_r14.py's simulation harness).
DEFAULT_HARVEST_WORKERS = 1

# RUN_PARALLEL_SETTINGS: the run()-wired, process-global seam that carries
# the CLI-resolved settings into harvest_category/fetch_top_datasets
# WITHOUT changing their call arity (run() must keep calling
# harvest_category with its exact five-argument shape — r9's
# manifest-incremental test monkeypatches a five-parameter double).
# Same ownership pattern as the R-11 FRESHNESS_STRATEGIES seam: run() is
# the ONLY writer, it writes once per run()-entry on the main thread
# BEFORE any pool exists, and harvest_category captures the values into
# locals at entry (workers never read this table mid-flight).
RUN_PARALLEL_SETTINGS: Dict[str, Any] = {
    "workers": DEFAULT_HARVEST_WORKERS,
    "llm_timeout": GEMMA_TIMEOUT_SECONDS,
}

# R-16 (R-13 lever, carried R-5/R-8 recovery brief): run()-owned switch
# for --no-schema-cache. Same ownership shape as RUN_PARALLEL_SETTINGS
# (run() is the only writer, once per entry, before the mode loop; a
# direct harvest_category caller always sees the module default True).
# False means this run's verdicts BYPASS cache READS (every dataset is
# a fresh LLM consultation) while fresh validated maps are still
# STORED — the operator lever that re-judges a dataset whose cached
# verdict is stale or poisoned without deleting rows wholesale
# (--clear-schema-cache is the deleting variant).
SCHEMA_CACHE_READS_ENABLED: bool = True


def _dataset_row_dict(row: Tuple[Any, ...]) -> Dict[str, Any]:
    """
    Maps one harvested_datasets SELECT tuple to the dataset_row dict shape
    (R-9: the single mapper shared by dataset_row and category_rows, so the
    manifest's per-dataset entries are structurally identical to the row
    consumers already know). Column order: dataset_id, category,
    rank_source, sha, last_modified, license, status, records_saved,
    quarantined, schema_json, attempts, next_eligible_at, updated_at.
    """
    return {
        "dataset_id": row[0],
        "category": row[1],
        "rank_source": row[2],
        "sha": row[3],
        "last_modified": row[4],
        "license": row[5],
        "status": row[6],
        "records_saved": row[7],
        "quarantined": row[8],
        "schema_json": row[9],
        "attempts": row[10],
        "next_eligible_at": row[11],
        "updated_at": row[12],
    }


class HarvesterStateDB:
    def __init__(self, db_path: str):
        self.conn = sqlite3.connect(db_path)
        self.conn.execute(
            """
            CREATE TABLE IF NOT EXISTS harvested_datasets (
                dataset_id TEXT NOT NULL,
                category TEXT NOT NULL,
                rank_source TEXT NOT NULL,
                sha TEXT,
                last_modified TEXT,
                license TEXT,
                status TEXT NOT NULL,
                records_saved INTEGER DEFAULT 0,
                quarantined INTEGER DEFAULT 0,
                schema_json TEXT,
                attempts INTEGER DEFAULT 0,
                next_eligible_at TEXT,
                updated_at TEXT NOT NULL,
                PRIMARY KEY (dataset_id, category)
            )
            """
        )
        # R-4 (C-4): content split-ownership index. The first writer of a
        # given sha256(full_code) permanently owns that content's split;
        # CREATE TABLE IF NOT EXISTS doubles as the migration for pre-R-4 DBs.
        self.conn.execute(
            """
            CREATE TABLE IF NOT EXISTS content_index (
                content_sha256 TEXT PRIMARY KEY,
                split TEXT NOT NULL,
                first_source_dataset TEXT NOT NULL,
                first_category TEXT NOT NULL,
                first_seen_at TEXT NOT NULL
            )
            """
        )
        # R-4 iteration 2 (QAQC F-1): per-category presence ledger. One row per
        # (content_sha256, category) actually WRITTEN into that category — this
        # is the exact-duplicate dedup key; content_index above remains the
        # global split owner. Exact duplicates are skipped per category, no
        # matter which dataset (or which foreign category) owns the content.
        self.conn.execute(
            """
            CREATE TABLE IF NOT EXISTS content_category (
                content_sha256 TEXT NOT NULL,
                category TEXT NOT NULL,
                first_source_dataset TEXT NOT NULL,
                first_seen_at TEXT NOT NULL,
                PRIMARY KEY (content_sha256, category)
            )
            """
        )
        # R-2: flags for filesystem<->DB reconciliation (legacy-tree
        # migration markers). Plain key/value store; CREATE TABLE IF NOT
        # EXISTS doubles as the migration for pre-R-2 databases.
        self.conn.execute(
            """
            CREATE TABLE IF NOT EXISTS harvest_meta (
                key TEXT PRIMARY KEY,
                value TEXT NOT NULL
            )
            """
        )
        # R-13 (Opt-1): schema-map cache — validated (post-parse_schema_map,
        # all-literal) schema maps keyed by (category, dataset_id, column
        # fingerprint). The fingerprint is the canonical JSON array of the
        # sorted preview-column union (_column_fingerprint), deliberately
        # NOT the upstream sha/last_modified: a version bump with unchanged
        # column names reuses the cached verdict and makes ZERO LLM calls,
        # while the R-3 harvest-site re-validation and the R-5 sha-driven
        # eligibility stay authoritative for everything column names do
        # not determine. `category` is part of the key because the Gemma
        # verdict is CATEGORY-RELATIVE (the prompt names the target
        # category and modality) — serving one category's cached verdict
        # to another would smuggle a cross-category decision. BOTH
        # verdicts are cached: rejections are the expensive steady-state
        # waste (an unchanged-columns re-upload would otherwise re-buy a
        # full LLM round trip just to be told "no" again). Rows are small
        # in practice — one canonical 6-key map (fixed keys; column names
        # from the dataset), a few hundred bytes per (category, dataset,
        # column-set) — and the `reason` string's length is bounded since
        # R-16: parse_schema_map caps it at _REASON_MAX_CHARS (500) with
        # an ellipsis marker, so a pathological LLM reply can no longer
        # survive store -> lookup -> parse verbatim (the R-13 residual).
        # Map bytes still never reach corpus records (normalize_row
        # consumes only the column fields) and the manifest's per-dataset
        # entries expose a fixed key whitelist, never the map.
        #
        # R-16 cache decisions, recorded where an operator would look:
        #   EVICTION/MAX-AGE: deliberately none (no TTL, no row cap —
        #   ratified at R-13: the verdict is column-determined state,
        #   not a cache of perishable content). Each row carries
        #   created_at/updated_at, so an operator CAN age-audit the
        #   table; recovery is manual and total: --clear-schema-cache
        #   (see run()) deletes rows wholesale or per dataset/category,
        #   and --no-schema-cache bypasses reads for one run (a fresh
        #   LLM verdict is still STORED, healing any sticky row).
        #   PROMPT/MODALITY STALENESS: accepted and documented. The key
        #   is (category, dataset_id, columns) with NO prompt-version or
        #   modality discriminator: modality is category-fixed (one
        #   categories.yaml entry per category), and GEMMA_SCHEMA_PROMPT
        #   changes only with code releases — a cache row may therefore
        #   outlive the prompt that produced it. The verdict it holds is
        #   a column-mapping judgment, which a prompt refresh rarely
        #   alters; when one does, the recovery path above is the lever
        #   (clear the rows and re-harvest). The alternative — a
        #   prompt-version string in the key — was rejected because it
        #   silently invalidates every cached verdict on each release.
        # CREATE TABLE IF NOT EXISTS doubles as the migration for
        # pre-R-13 databases (schema < 5).
        self.conn.execute(
            """
            CREATE TABLE IF NOT EXISTS schema_map_cache (
                category TEXT NOT NULL,
                dataset_id TEXT NOT NULL,
                col_fingerprint TEXT NOT NULL,
                schema_json TEXT NOT NULL,
                created_at TEXT NOT NULL,
                updated_at TEXT NOT NULL,
                PRIMARY KEY (category, dataset_id, col_fingerprint)
            )
            """
        )
        # NEAR-2: canonical-content split-ownership table. One row per
        # canonical content key (the tokenize-based, comment/whitespace-
        # insensitive _canonical_content_key): the FIRST-SEEN content
        # sha256 to claim the key is its owner, and every formatting
        # variant sharing the key follows the owner's content_index split
        # at compaction. This closes the measured cross-split near-
        # duplicate leak (69 pairs on the LIVE python corpus, NEAR-1)
        # without deleting or merging any record and without touching
        # full_code, the exact content hashes, or the record schema.
        # CREATE TABLE IF NOT EXISTS doubles as the v5 -> v6 migration
        # for pre-NEAR-2 databases (schema < 6): the table starts empty
        # and compaction claims ownership on its first pass, so existing
        # owner splits are preserved and only variants move.
        self.conn.execute(
            """
            CREATE TABLE IF NOT EXISTS canonical_owner (
                canonical_key TEXT PRIMARY KEY,
                content_sha256 TEXT NOT NULL,
                first_seen_at TEXT NOT NULL
            )
            """
        )
        # P0-3 (remediation report 2026-12-02, "Enforce license policy at
        # promotion"): the review-decision ledger behind the strict export
        # gate. One row per (dataset, category, revision): the operator's
        # recorded verdict for a contributor whose license metadata alone
        # cannot resolve the export decision (missing / "other" /
        # ambiguous multi-license / policy-tightened cases). `sha` holds
        # the STAGING SHA-KEY (the _dataset_sha_key form — "unknown"
        # sentinel included) so decisions join the corpus/staging
        # identity directly. CREATE TABLE IF NOT EXISTS doubles as the
        # v6 -> v7 migration for pre-P0-3 databases: the table starts
        # empty, and the gate treats a decision-less contributor as
        # un-resolved until reviewed — never as allowed by silence.
        self.conn.execute(
            """
            CREATE TABLE IF NOT EXISTS license_decisions (
                dataset_id TEXT NOT NULL,
                category TEXT NOT NULL,
                sha TEXT NOT NULL,
                decision TEXT NOT NULL CHECK (decision IN ('allow', 'block')),
                decided_by TEXT,
                decided_at TEXT NOT NULL,
                note TEXT,
                PRIMARY KEY (dataset_id, category, sha)
            )
            """
        )
        # Audit P0P1-2026-12-02_iter1 (F3): the SOURCE SPLIT-ROLE review
        # ledger, deliberately SEPARATE from `license_decisions` — a
        # source split's training eligibility and a contributor's license
        # are distinct reviews with distinct scopes. One row per
        # (dataset, split): the operator's verdict that an UNKNOWN-role
        # source split (e.g. `filedata`) is eligible ("allow") or not
        # ("block") for training acquisition. Named evaluation splits are
        # NEVER decidable here — holdout precedence in _source_split_role
        # blocks them regardless of any recorded decision. CREATE TABLE
        # IF NOT EXISTS doubles as the v7 -> v8 migration: the table
        # starts empty and an unreviewed unknown-role contributor stays
        # blocked (never allowed by silence).
        self.conn.execute(
            """
            CREATE TABLE IF NOT EXISTS split_role_decisions (
                dataset_id TEXT NOT NULL,
                split TEXT NOT NULL,
                decision TEXT NOT NULL CHECK (decision IN ('allow', 'block')),
                decided_by TEXT,
                decided_at TEXT NOT NULL,
                note TEXT,
                PRIMARY KEY (dataset_id, split)
            )
            """
        )
        # SRC-RETIRE-1 (operator ruling 2026-12-04, promotion review): the
        # SOURCE-RETIREMENT ledger. One row per (dataset, category) the
        # operator excluded from the exported corpus: the revision that
        # was CURRENT at retirement (`sha` holds the STAGING SHA-KEY, the
        # _dataset_sha_key form, mirroring license_decisions — evidence
        # of what the corpus pointed at, not the row scope: retirement
        # strips the dataset's rows at EVERY revision), the rows the
        # lever removed per view, the operator identity, the rationale,
        # and the UTC timestamp. Scoped (dataset, category) — NOT the
        # revision: an exclusion is a corpus-membership decision.
        # retired_by/note are NOT NULL by design: an exclusion without
        # attributable rationale is not evidence (the CLI enforces it,
        # this constraint re-pins it at the storage layer). CREATE TABLE
        # IF NOT EXISTS doubles as the v8 -> v9 migration: an existing
        # database gains the empty ledger on open (user_version bumps
        # under the existing gate), a fresh one is created with it — the
        # same additive pattern as license_decisions (v7) and
        # split_role_decisions (v8). Rows are written ONLY by
        # --retire-source (see _run_retire_source); the export gate reads
        # the ledger and surfaces it, never mutates it. Staging is never
        # deleted by a retirement (preserve-staging discipline, --recover).
        self.conn.execute(
            """
            CREATE TABLE IF NOT EXISTS retired_sources (
                dataset_id TEXT NOT NULL,
                category TEXT NOT NULL,
                sha TEXT NOT NULL,
                rows_removed_train INTEGER NOT NULL,
                rows_removed_eval INTEGER NOT NULL,
                retired_by TEXT NOT NULL,
                note TEXT NOT NULL,
                retired_at TEXT NOT NULL,
                PRIMARY KEY (dataset_id, category)
            )
            """
        )
        # DEFER-UNVERIFIED-1 (operator ruling 2026-12-05, promotion review):
        # the DEFERRAL ledger — the RECOVERABLE sibling of retired_sources.
        # One row per (dataset, category) whose view rows were MOVED into a
        # preserved archive instead of deleted: the revision at deferral
        # (`revision` holds the STAGING SHA-KEY, the _dataset_sha_key form,
        # mirroring the retirement ledger — evidence, not scope: the lever
        # strips the dataset's rows at EVERY revision), the rows deferred
        # per view, the archive location + integrity (path, sha256, bytes),
        # the DUP-CHECK-1 duplicate profile as JSON (NULL when no report
        # was supplied — counts are never invented), the operator identity,
        # the rationale, the UTC timestamp and the verification status
        # ("pending-verification" at write; a later verification pass owns
        # that field). PK (dataset_id, category): a re-deferral after a
        # re-materialization UPSERTS the row (one live entry per scope) and
        # the superseded archive stays on disk, referenced from the new
        # provenance sidecar's deferral_history. CREATE TABLE IF NOT EXISTS
        # doubles as the v9 -> v10 migration (the established additive-table
        # pattern: an existing database gains the empty ledger on open, a
        # fresh one is created with it). Rows are written ONLY by
        # --defer-source (see _run_defer_source); the export gate reads the
        # ledger and surfaces it, never mutates it.
        self.conn.execute(
            """
            CREATE TABLE IF NOT EXISTS deferred_sources (
                dataset_id TEXT NOT NULL,
                category TEXT NOT NULL,
                revision TEXT NOT NULL,
                rows_deferred_train INTEGER NOT NULL,
                rows_deferred_eval INTEGER NOT NULL,
                archive_path TEXT NOT NULL,
                archive_sha256 TEXT NOT NULL,
                archive_bytes INTEGER NOT NULL,
                duplicate_profile TEXT,
                deferred_by TEXT NOT NULL,
                note TEXT NOT NULL,
                deferred_at TEXT NOT NULL,
                status TEXT NOT NULL,
                PRIMARY KEY (dataset_id, category)
            )
            """
        )
        # TOMB-1 (CA CONTRACT §9a, owner decision 2026-12-10): the REQUEST
        # TOMBSTONE — the harvester-side record of a harvest request, and
        # the ONLY one. Exactly two columns: the request id (the stable
        # identity minted by the Corpus Architect, pattern
        # ^REQ-[0-9]{4}-[0-9]{2}-[0-9]{2}-[0-9]{3}$ — validated by the CLI
        # before any write) and the UTC ISO-8601 stamp of when the
        # tombstone was opened. There is deliberately NO column for the
        # ask, the protocol, the verdict or the outcome: all request state
        # lives in the Corpus Architect, and this table is structurally
        # incapable of storing any of it (the ownership rule enforced at
        # the storage layer). The harvester knows only that a request was
        # received and is open, and forgets it once the CA clears the
        # work. CREATE TABLE IF NOT EXISTS doubles as the v10 -> v11
        # migration (the established additive-table pattern: an existing
        # database gains the empty table on open, a fresh one is created
        # with it; user_version bumps under the existing version gate).
        # Rows are written ONLY by --open-request and deleted ONLY by
        # --clear-request (see the TOMB-1 block below _recovery_clear_
        # schema_cache); re-opening an id PRESERVES the original
        # opened_at (idempotent). The harvest path (harvest_category,
        # discovery, statuses, compaction, the export gate) never reads
        # or writes this table — per-dataset harvest state is not
        # request state.
        self.conn.execute(
            """
            CREATE TABLE IF NOT EXISTS request_tombstones (
                request_id TEXT PRIMARY KEY,
                opened_at TEXT NOT NULL
            )
            """
        )
        # Backfill for DBs upgraded mid-flight from the iteration-1 schema:
        # a content_index row means its owning category was written, so
        # mirror it into the presence ledger. INSERT OR IGNORE keeps
        # already-mirrored rows converged, but it does not make the
        # backfill a no-op (see below). (Foreign-category writes made by
        # iteration 1 left no row to backfill — such content is re-written
        # at most once more, then deduped normally.)
        #
        # R-2 (binding handoff (c)): the backfill is version-gated on
        # PRAGMA user_version — it re-runs once per schema bump, when a
        # database at schema < SCHEMA_VERSION is first opened by this code
        # (the 2 -> 3 bump in R-5 re-ran it). INSERT OR IGNORE re-creates
        # transient phantom presence rows for content_index claims with no
        # physical staging backing (the iteration-1 claim-before-write
        # failure scar). These are harmless: start-of-category compaction
        # rebuilds content_category as a derived cache from the materialized
        # staging set before any row loop consults it, so no dedup decision
        # ever reads a phantom row.
        schema_version = self.conn.execute("PRAGMA user_version").fetchone()[0]
        if schema_version < SCHEMA_VERSION:
            self.conn.execute(
                "INSERT OR IGNORE INTO content_category"
                " (content_sha256, category, first_source_dataset, first_seen_at)"
                " SELECT content_sha256, first_category, first_source_dataset, first_seen_at"
                " FROM content_index"
            )
            self.conn.execute(f"PRAGMA user_version = {SCHEMA_VERSION}")
        self.conn.commit()
        self._ensure_attempts_column()
        self._ensure_next_eligible_at_column()
        self._ensure_license_column()

    def _ensure_attempts_column(self) -> None:
        """Lightweight migration: databases created before R-3 lack `attempts`."""
        columns = {row[1] for row in self.conn.execute("PRAGMA table_info(harvested_datasets)")}
        if "attempts" not in columns:
            self.conn.execute("ALTER TABLE harvested_datasets ADD COLUMN attempts INTEGER DEFAULT 0")
            self.conn.commit()

    def _ensure_next_eligible_at_column(self) -> None:
        """
        Lightweight migration: databases created before R-5 (schema < 3) lack
        `next_eligible_at`. Existing rows get NULL = immediately eligible one
        more time; the backoff engages on their next failure recording.
        """
        columns = {row[1] for row in self.conn.execute("PRAGMA table_info(harvested_datasets)")}
        if "next_eligible_at" not in columns:
            self.conn.execute("ALTER TABLE harvested_datasets ADD COLUMN next_eligible_at TEXT")
            self.conn.commit()

    def _ensure_license_column(self) -> None:
        """
        Lightweight migration: databases created before R-8 (schema < 4)
        lack `license`. Existing rows keep NULL (their license was never
        captured); the column populates on each row's next recording.
        """
        columns = {row[1] for row in self.conn.execute("PRAGMA table_info(harvested_datasets)")}
        if "license" not in columns:
            self.conn.execute("ALTER TABLE harvested_datasets ADD COLUMN license TEXT")
            self.conn.commit()

    def needs_harvest(self, dataset_id: str, category: str, sha: Optional[str], last_modified: str) -> bool:
        """
        R-5 eligibility gate: True when the dataset should be attempted this
        run. Any upstream (sha, last_modified) change re-enables everything
        and resets the streak. Otherwise: terminal and version-stable
        (EMPTY_DATASET) statuses skip; backoff statuses skip until
        next_eligible_at passes; the count-capped zero-yield family stays
        immediately re-eligible.
        """
        cur = self.conn.execute(
            "SELECT sha, last_modified, status, next_eligible_at FROM harvested_datasets"
            " WHERE dataset_id=? AND category=?",
            (dataset_id, category),
        )
        row = cur.fetchone()
        if row is None:
            return True
        prev_sha, prev_mod, prev_status, next_eligible = row
        if prev_sha != sha or prev_mod != last_modified:
            return True
        # M-6: legacy rows may still carry suffixed ("CODE: detail") statuses.
        base_code = prev_status.split(":", 1)[0].strip() if prev_status else ""
        if base_code in TERMINAL_STATUSES or base_code == "EMPTY_DATASET":
            return False
        if next_eligible:
            try:
                eligible_at = datetime.fromisoformat(next_eligible)
            except ValueError:
                eligible_at = None  # corrupt value: fail open (attempt once)
            if eligible_at is not None:
                if eligible_at.tzinfo is None:
                    eligible_at = eligible_at.replace(tzinfo=timezone.utc)
                if datetime.now(timezone.utc) < eligible_at:
                    return False
        return True

    def record_result(
        self,
        dataset_id: str,
        category: str,
        rank_source: str,
        sha: Optional[str],
        last_modified: str,
        status: str,
        records_saved: int = 0,
        quarantined: int = 0,
        schema_map: Optional[Dict[str, Any]] = None,
        license: Optional[str] = None,
    ) -> str:
        """
        Records one harvest outcome and advances the R-5 retry state machine
        (full semantics in the taxonomy block above the class).

        Status normalization (M-6): a "CODE: detail" status is stored as the
        short code, with the detail routed to schema_json.error_detail;
        unknown statuses are truncated to 64 chars. The stored status is
        therefore always <= 64 chars and never carries raw exception text.

        `license` (R-8): the dataset's upstream license as captured at
        discovery time — None when none is published/available. Stored on
        every recording; legacy pre-R-8 rows carry NULL until re-recorded.

        Returns the status ACTUALLY STORED (post normalization and
        dead-letter escalation) — R-9's per-run status counters count this
        value, so a HARVESTED_EMPTY recording that hits the attempt cap is
        observable as YIELD_EXHAUSTED by its caller.
        """
        base_code = status.split(":", 1)[0].strip()
        detail = status.split(":", 1)[1].strip() if ":" in status else ""
        payload = dict(schema_map or {})
        if detail and "error_detail" not in payload:
            payload["error_detail"] = detail[:500]
        stored_status = base_code if base_code in _KNOWN_STATUS_CODES else status[:64]

        # R-3/R-5 streak bookkeeping: ONE consecutive-failure streak shared
        # by both retry families (interleaving decision documented in the
        # taxonomy block). A version change or non-failure outcome resets it.
        cur = self.conn.execute(
            "SELECT sha, last_modified, attempts FROM harvested_datasets WHERE dataset_id=? AND category=?",
            (dataset_id, category),
        )
        row = cur.fetchone()
        prev_attempts = 0
        same_version = False
        if row is not None:
            prev_sha, prev_mod, prev_attempts = row
            prev_attempts = prev_attempts if prev_attempts is not None else 0
            same_version = prev_sha == sha and prev_mod == last_modified

        attempts = 0
        next_eligible_at: Optional[str] = None
        is_retryable_failure = (
            stored_status in ZERO_YIELD_STATUSES
            or stored_status in TRANSIENT_ERROR_STATUSES
            or stored_status == "EMPTY_DATASET"
        )
        if is_retryable_failure:
            attempts = (prev_attempts if same_version else 0) + 1
        if stored_status in ZERO_YIELD_STATUSES:
            if attempts >= MAX_ZERO_YIELD_ATTEMPTS:
                stored_status = "YIELD_EXHAUSTED"
        elif stored_status in TRANSIENT_ERROR_STATUSES:
            if attempts >= MAX_ERROR_ATTEMPTS:
                stored_status = "ERROR_EXHAUSTED"
            else:
                delay = min(
                    ERROR_BACKOFF_BASE_SECONDS * (2 ** (attempts - 1)),
                    ERROR_BACKOFF_MAX_SECONDS,
                )
                next_eligible_at = (
                    datetime.now(timezone.utc) + timedelta(seconds=delay)
                ).isoformat()
        # EMPTY_DATASET: increments the shared streak but sets neither a
        # timer nor an escalation — needs_harvest skips it until the
        # upstream version changes (version-stable semantics).

        now = datetime.now(timezone.utc).isoformat()
        self.conn.execute(
            """
            INSERT INTO harvested_datasets
                (dataset_id, category, rank_source, sha, last_modified, license, status, records_saved, quarantined, schema_json, attempts, next_eligible_at, updated_at)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            ON CONFLICT(dataset_id, category) DO UPDATE SET
                rank_source=excluded.rank_source,
                sha=excluded.sha,
                last_modified=excluded.last_modified,
                license=excluded.license,
                status=excluded.status,
                records_saved=excluded.records_saved,
                quarantined=excluded.quarantined,
                schema_json=excluded.schema_json,
                attempts=excluded.attempts,
                next_eligible_at=excluded.next_eligible_at,
                updated_at=excluded.updated_at
            """,
            (
                dataset_id,
                category,
                rank_source,
                sha,
                last_modified,
                license,
                stored_status,
                records_saved,
                quarantined,
                json.dumps(payload),
                attempts,
                next_eligible_at,
                now,
            ),
        )
        self.conn.commit()
        return stored_status

    # -------------------------------------------- R-4 (C-4) content-ownership index

    def lookup_content(self, content_sha256: str) -> Optional[Dict[str, str]]:
        """Returns the split-ownership claim for a sha256(full_code), or None."""
        row = self.conn.execute(
            "SELECT split, first_source_dataset, first_category, first_seen_at"
            " FROM content_index WHERE content_sha256=?",
            (content_sha256,),
        ).fetchone()
        if row is None:
            return None
        return {
            "split": row[0],
            "first_source_dataset": row[1],
            "first_category": row[2],
            "first_seen_at": row[3],
        }

    def claim_content(self, content_sha256: str, split: str, dataset_id: str, category: str) -> None:
        """
        Records the first (owning) claim for a content hash. INSERT OR IGNORE:
        once claimed, the stored split wins over the current eval_holdout_ratio
        forever — a ratio change between runs must never reshuffle claimed
        content, and a later claimant never overwrites the original owner.
        """
        self.conn.execute(
            "INSERT OR IGNORE INTO content_index"
            " (content_sha256, split, first_source_dataset, first_category, first_seen_at)"
            " VALUES (?, ?, ?, ?, ?)",
            (
                content_sha256,
                split,
                dataset_id,
                category,
                datetime.now(timezone.utc).isoformat(),
            ),
        )
        self.conn.commit()

    # Engineering note (perf, non-binding at current volumes): both
    # content methods commit per record (one fsync-backed commit per row).
    # That is deliberate durability-first behavior — a presence claim or
    # split-ownership claim must never survive a crash uncommitted, or
    # the R-2 stage-then-claim discipline would need replay logic.
    # Batch transactions remain a possible optimization if corpus
    # volumes ever make the per-row fsync measurable; concurrent-run
    # races are out of scope by the single-process L-8 design (the R-16
    # run lockfile serializes whole runs).

    def lookup_canonical_owner(self, canonical_key: str) -> Optional[str]:
        """
        NEAR-2: the content_sha256 that first claimed a canonical content
        key (the split-ownership owner of that canonical content), or None.
        """
        row = self.conn.execute(
            "SELECT content_sha256 FROM canonical_owner WHERE canonical_key=?",
            (canonical_key,),
        ).fetchone()
        return row[0] if row is not None else None

    def claim_canonical_owner(self, canonical_key: str, content_sha256: str) -> bool:
        """
        NEAR-2: records the first (owning) content sha for a canonical
        content key; returns True only for the FIRST claimant.
        INSERT OR IGNORE, mirroring claim_content: a later claimant never
        overwrites the original owner, so a formatting variant that
        arrives after its canonical peer follows that peer's split forever.
        """
        cur = self.conn.execute(
            "INSERT OR IGNORE INTO canonical_owner"
            " (canonical_key, content_sha256, first_seen_at)"
            " VALUES (?, ?, ?)",
            (
                canonical_key,
                content_sha256,
                datetime.now(timezone.utc).isoformat(),
            ),
        )
        self.conn.commit()
        return cur.rowcount == 1

    def lookup_category_occurrence(self, content_sha256: str, category: str) -> Optional[Dict[str, str]]:
        """Returns the first-write record for (sha256(full_code), category), or None."""
        row = self.conn.execute(
            "SELECT first_source_dataset, first_seen_at FROM content_category"
            " WHERE content_sha256=? AND category=?",
            (content_sha256, category),
        ).fetchone()
        if row is None:
            return None
        return {"first_source_dataset": row[0], "first_seen_at": row[1]}

    def claim_category_occurrence(self, content_sha256: str, category: str, dataset_id: str) -> bool:
        """
        Records that (content_sha256, category) has been written; returns True
        only for the FIRST occurrence in that category (INSERT OR IGNORE,
        cursor.rowcount == 1). Split ownership stays in content_index.
        """
        cur = self.conn.execute(
            "INSERT OR IGNORE INTO content_category"
            " (content_sha256, category, first_source_dataset, first_seen_at)"
            " VALUES (?, ?, ?, ?)",
            (content_sha256, category, dataset_id, datetime.now(timezone.utc).isoformat()),
        )
        self.conn.commit()
        return cur.rowcount == 1

    # ----------------------------------------- R-2 (C-2) staging/migration state

    def get_meta(self, key: str) -> Optional[str]:
        """Returns a harvest_meta flag value, or None when unset."""
        row = self.conn.execute("SELECT value FROM harvest_meta WHERE key=?", (key,)).fetchone()
        return row[0] if row else None

    def set_meta(self, key: str, value: str) -> None:
        """Sets a harvest_meta flag (idempotent)."""
        self.conn.execute(
            "INSERT OR REPLACE INTO harvest_meta (key, value) VALUES (?, ?)",
            (key, value),
        )
        self.conn.commit()

    # ------------------- P0-3 (strict export gate) review-decision ledger

    def set_license_decision(
        self,
        dataset_id: str,
        category: str,
        sha: str,
        decision: str,
        decided_by: Optional[str] = None,
        note: Optional[str] = None,
    ) -> None:
        """
        Records (or overwrites) the operator's review decision for one
        contributor (dataset, category, staging sha-key). `decision` is
        "allow" or "block" — enforced by the CHECK constraint and
        re-validated here so direct callers fail loudly, not at COMMIT.
        The revision re-records the review timestamp; a re-harvest at a
        NEW revision produces a new sha-key and therefore needs its own
        decision (the ledger is per-REVISION by design — the report's
        "resolve a reviewed policy decision for every contributor and
        revision").
        """
        normalized = str(decision).strip().lower()
        if normalized not in ("allow", "block"):
            raise ValueError(
                f"license decision must be 'allow' or 'block', got {decision!r}"
            )
        self.conn.execute(
            """
            INSERT INTO license_decisions
                (dataset_id, category, sha, decision, decided_by, decided_at, note)
            VALUES (?, ?, ?, ?, ?, ?, ?)
            ON CONFLICT(dataset_id, category, sha) DO UPDATE SET
                decision=excluded.decision,
                decided_by=excluded.decided_by,
                decided_at=excluded.decided_at,
                note=excluded.note
            """,
            (
                dataset_id,
                category,
                sha,
                normalized,
                decided_by,
                datetime.now(timezone.utc).isoformat(),
                note,
            ),
        )
        self.conn.commit()

    def get_license_decision(self, dataset_id: str, category: str, sha: str) -> Optional[Dict[str, Any]]:
        """The recorded decision for one contributor, or None."""
        row = self.conn.execute(
            "SELECT decision, decided_by, decided_at, note FROM license_decisions"
            " WHERE dataset_id=? AND category=? AND sha=?",
            (dataset_id, category, sha),
        ).fetchone()
        if row is None:
            return None
        return {
            "decision": row[0],
            "decided_by": row[1],
            "decided_at": row[2],
            "note": row[3],
        }

    def set_split_role_decision(
        self,
        dataset_id: str,
        split: str,
        decision: str,
        decided_by: Optional[str] = None,
        note: Optional[str] = None,
    ) -> None:
        """
        Audit P0P1-2026-12-02_iter1 (F3): records (or overwrites) the
        operator's review decision for one source split (dataset, split).
        `decision` is "allow" or "block" — enforced by the CHECK
        constraint and re-validated here so direct callers fail loudly.
        Scope is the (dataset, split) pair — NOT the revision: a source
        split's role is a property of the dataset, and a re-harvest at a
        new revision of the SAME split must not silently re-open the
        question. Named evaluation splits (holdout role) are refused
        here outright: evaluation protection is not decidable.
        """
        normalized = str(decision).strip().lower()
        if normalized not in ("allow", "block"):
            raise ValueError(
                f"split-role decision must be 'allow' or 'block', got {decision!r}"
            )
        if not isinstance(split, str) or not split.strip():
            raise ValueError("split-role decision requires a non-blank split name")
        if _source_split_role(split) == "holdout":
            raise ValueError(
                f"split {split!r} is a held-out split; its role is not decidable"
            )
        self.conn.execute(
            """
            INSERT INTO split_role_decisions
                (dataset_id, split, decision, decided_by, decided_at, note)
            VALUES (?, ?, ?, ?, ?, ?)
            ON CONFLICT(dataset_id, split) DO UPDATE SET
                decision=excluded.decision,
                decided_by=excluded.decided_by,
                decided_at=excluded.decided_at,
                note=excluded.note
            """,
            (
                dataset_id,
                split.strip(),
                normalized,
                decided_by,
                datetime.now(timezone.utc).isoformat(),
                note,
            ),
        )
        self.conn.commit()

    def get_split_role_decision(self, dataset_id: str, split: str) -> Optional[Dict[str, Any]]:
        """The recorded split-role decision for (dataset, split), or None."""
        row = self.conn.execute(
            "SELECT decision, decided_by, decided_at, note FROM split_role_decisions"
            " WHERE dataset_id=? AND split=?",
            (dataset_id, split),
        ).fetchone()
        if row is None:
            return None
        return {
            "decision": row[0],
            "decided_by": row[1],
            "decided_at": row[2],
            "note": row[3],
        }

    # ------------------- SRC-RETIRE-1 source-retirement ledger

    def set_retired_source(
        self,
        dataset_id: str,
        category: str,
        sha: str,
        rows_removed_train: int,
        rows_removed_eval: int,
        retired_by: str,
        note: str,
    ) -> None:
        """
        SRC-RETIRE-1: records (or re-records) the retirement of one
        (dataset, category). The table's NOT NULL pair makes an
        unattributable/unrationalized exclusion impossible; this
        re-validates it for direct callers so a violation fails loudly,
        not at COMMIT (the set_license_decision idiom). `sha` is the
        revision CURRENT at retirement (staging sha-key form) — evidence,
        not scope: the lever strips the dataset's rows at every revision.
        Upsert on (dataset_id, category): a re-retirement that removes
        rows again (a crash-window/manual restore is the only way rows
        return — compaction filters ledgered rows at :4042-4043)
        re-records the fresh counts/revision/timestamp; the idempotent
        no-op path never calls this at all (see _run_retire_source), so
        a recorded event's evidence survives a repeat invocation byte-for-byte.
        """
        if not str(dataset_id).strip() or not str(category).strip():
            raise ValueError("retirement requires a non-blank dataset_id and category")
        if not str(retired_by).strip():
            raise ValueError("retirement requires a non-blank retired_by identity")
        if not str(note).strip():
            raise ValueError("retirement requires a non-blank rationale note")
        if not str(sha).strip():
            raise ValueError("retirement requires a non-blank revision sha-key")
        for label, value in (
            ("rows_removed_train", rows_removed_train),
            ("rows_removed_eval", rows_removed_eval),
        ):
            if not isinstance(value, int) or isinstance(value, bool) or value < 0:
                raise ValueError(
                    f"retirement {label} must be a non-negative integer, got {value!r}"
                )
        self.conn.execute(
            """
            INSERT INTO retired_sources
                (dataset_id, category, sha, rows_removed_train, rows_removed_eval,
                 retired_by, note, retired_at)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?)
            ON CONFLICT(dataset_id, category) DO UPDATE SET
                sha=excluded.sha,
                rows_removed_train=excluded.rows_removed_train,
                rows_removed_eval=excluded.rows_removed_eval,
                retired_by=excluded.retired_by,
                note=excluded.note,
                retired_at=excluded.retired_at
            """,
            (
                dataset_id,
                category,
                sha,
                rows_removed_train,
                rows_removed_eval,
                retired_by,
                note,
                datetime.now(timezone.utc).isoformat(),
            ),
        )
        self.conn.commit()

    def get_retired_source(self, dataset_id: str, category: str) -> Optional[Dict[str, Any]]:
        """The recorded retirement for (dataset, category), or None."""
        row = self.conn.execute(
            "SELECT sha, rows_removed_train, rows_removed_eval, retired_by, note, retired_at"
            " FROM retired_sources WHERE dataset_id=? AND category=?",
            (dataset_id, category),
        ).fetchone()
        if row is None:
            return None
        return {
            "dataset_id": dataset_id,
            "category": category,
            "sha": row[0],
            "rows_removed_train": row[1],
            "rows_removed_eval": row[2],
            "retired_by": row[3],
            "note": row[4],
            "retired_at": row[5],
        }

    def list_retired_sources(self, categories: Optional[List[str]] = None) -> List[Dict[str, Any]]:
        """
        Every recorded retirement (optionally filtered to `categories`),
        ordered (category, dataset_id) for a stable report section.
        Read-only; the shape matches get_retired_source.
        """
        columns = (
            "dataset_id, category, sha, rows_removed_train, rows_removed_eval,"
            " retired_by, note, retired_at"
        )
        if categories:
            placeholders = ", ".join("?" for _ in categories)
            rows = self.conn.execute(
                f"SELECT {columns} FROM retired_sources WHERE category IN ({placeholders})"
                " ORDER BY category, dataset_id",
                tuple(categories),
            ).fetchall()
        else:
            rows = self.conn.execute(
                f"SELECT {columns} FROM retired_sources ORDER BY category, dataset_id"
            ).fetchall()
        return [
            {
                "dataset_id": row[0],
                "category": row[1],
                "sha": row[2],
                "rows_removed_train": row[3],
                "rows_removed_eval": row[4],
                "retired_by": row[5],
                "note": row[6],
                "retired_at": row[7],
            }
            for row in rows
        ]

    # --------------------------------------------- DEFER-UNVERIFIED-1 ledger

    def set_deferred_source(
        self,
        dataset_id: str,
        category: str,
        revision: str,
        rows_deferred_train: int,
        rows_deferred_eval: int,
        archive_path: str,
        archive_sha256: str,
        archive_bytes: int,
        duplicate_profile: Optional[Dict[str, Any]],
        deferred_by: str,
        note: str,
        deferred_at: str,
        status: str,
    ) -> None:
        """
        Record one --defer-source event (see _run_defer_source); the
        set_retired_source idiom with the archive/evidence columns added.
        `revision` is the sha-key CURRENT at deferral (staging sha-key
        form) — evidence, not scope: the lever strips the dataset's rows
        at every revision. `duplicate_profile` is the DUP-CHECK-1 sources
        block (stored as JSON; None = no report was supplied, NULL in the
        column — never invented counts). Upsert on (dataset_id, category):
        a re-deferral that actually moves rows again (a crash-window/
        manual restore is the only re-appearance path — compaction
        filters ledgered rows at :4042-4043) re-records the fresh
        event with a NEW archive reference; the superseded archive
        file stays on disk and the provenance sidecar chains it in
        deferral_history. The idempotent no-op path never calls this,
        so evidence survives a repeat invocation byte-for-byte; the
        deferred_at (UTC ISO) is caller-supplied: row+sidecar share it.
        """
        if not str(dataset_id).strip() or not str(category).strip():
            raise ValueError("deferral requires a non-blank dataset_id and category")
        if not str(deferred_by).strip():
            raise ValueError("deferral requires a non-blank deferred_by identity")
        if not str(note).strip():
            raise ValueError("deferral requires a non-blank rationale note")
        if not str(revision).strip():
            raise ValueError("deferral requires a non-blank revision sha-key")
        if not str(archive_path).strip():
            raise ValueError("deferral requires a non-blank archive_path")
        if not re.fullmatch(r"[0-9a-f]{64}", str(archive_sha256)):
            raise ValueError(
                f"deferral archive_sha256 must be 64 lowercase hex chars, got {archive_sha256!r}"
            )
        if not str(deferred_at).strip():
            raise ValueError("deferral requires a non-blank deferred_at stamp")
        if not str(status).strip():
            raise ValueError("deferral requires a non-blank status")
        if duplicate_profile is not None and not isinstance(duplicate_profile, dict):
            raise ValueError(
                f"deferral duplicate_profile must be a dict or None, got {type(duplicate_profile).__name__}"
            )
        for label, value in (
            ("rows_deferred_train", rows_deferred_train),
            ("rows_deferred_eval", rows_deferred_eval),
            ("archive_bytes", archive_bytes),
        ):
            if not isinstance(value, int) or isinstance(value, bool) or value < 0:
                raise ValueError(
                    f"deferral {label} must be a non-negative integer, got {value!r}"
                )
        self.conn.execute(
            """
            INSERT INTO deferred_sources
                (dataset_id, category, revision, rows_deferred_train, rows_deferred_eval,
                 archive_path, archive_sha256, archive_bytes, duplicate_profile,
                 deferred_by, note, deferred_at, status)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            ON CONFLICT(dataset_id, category) DO UPDATE SET
                revision=excluded.revision,
                rows_deferred_train=excluded.rows_deferred_train,
                rows_deferred_eval=excluded.rows_deferred_eval,
                archive_path=excluded.archive_path,
                archive_sha256=excluded.archive_sha256,
                archive_bytes=excluded.archive_bytes,
                duplicate_profile=excluded.duplicate_profile,
                deferred_by=excluded.deferred_by,
                note=excluded.note,
                deferred_at=excluded.deferred_at,
                status=excluded.status
            """,
            (
                dataset_id,
                category,
                revision,
                rows_deferred_train,
                rows_deferred_eval,
                archive_path,
                archive_sha256,
                archive_bytes,
                None
                if duplicate_profile is None
                else json.dumps(duplicate_profile, sort_keys=True, ensure_ascii=False),
                deferred_by,
                note,
                deferred_at,
                status,
            ),
        )
        self.conn.commit()

    _DEFERRED_COLUMNS = (
        "dataset_id, category, revision, rows_deferred_train, rows_deferred_eval,"
        " archive_path, archive_sha256, archive_bytes, duplicate_profile,"
        " deferred_by, note, deferred_at, status"
    )

    def get_deferred_source(self, dataset_id: str, category: str) -> Optional[Dict[str, Any]]:
        """The live deferral entry for (dataset, category), or None. The
        duplicate_profile column is returned PARSED (dict or None)."""
        row = self.conn.execute(
            f"SELECT {self._DEFERRED_COLUMNS} FROM deferred_sources"
            " WHERE dataset_id=? AND category=?",
            (dataset_id, category),
        ).fetchone()
        if row is None:
            return None
        return self._deferred_row_to_dict(tuple(row))

    def list_deferred_sources(self, categories: Optional[List[str]] = None) -> List[Dict[str, Any]]:
        """
        Every live deferral entry (optionally filtered to `categories`),
        ordered (category, dataset_id) for a stable report section.
        Read-only; the shape matches get_deferred_source.
        """
        if categories:
            placeholders = ", ".join("?" for _ in categories)
            rows = self.conn.execute(
                f"SELECT {self._DEFERRED_COLUMNS} FROM deferred_sources"
                f" WHERE category IN ({placeholders}) ORDER BY category, dataset_id",
                tuple(categories),
            ).fetchall()
        else:
            rows = self.conn.execute(
                f"SELECT {self._DEFERRED_COLUMNS} FROM deferred_sources"
                " ORDER BY category, dataset_id"
            ).fetchall()
        return [self._deferred_row_to_dict(row) for row in rows]

    @staticmethod
    def _deferred_row_to_dict(row: Tuple[Any, ...]) -> Dict[str, Any]:
        profile_raw = row[8]
        try:
            profile = json.loads(profile_raw) if profile_raw is not None else None
        except ValueError:
            profile = None  # defensive: an unreadable blob surfaces as absent, never fake
        return {
            "dataset_id": row[0],
            "category": row[1],
            "revision": row[2],
            "rows_deferred_train": row[3],
            "rows_deferred_eval": row[4],
            "archive_path": row[5],
            "archive_sha256": row[6],
            "archive_bytes": row[7],
            "duplicate_profile": profile,
            "deferred_by": row[9],
            "note": row[10],
            "deferred_at": row[11],
            "status": row[12],
        }

    # ------------------------------------------- R-13 (Opt-1) schema-map cache

    def lookup_schema_map(self, category: str, dataset_id: str, col_fingerprint: str) -> Optional[str]:
        """
        Returns the cached schema-map JSON text for (category, dataset_id,
        col_fingerprint), or None on a miss. The stored text is UNTRUSTED
        state-DB content: every caller must rehydrate it through
        parse_schema_map with the live preview keys (the carried R-1
        binding) before use. This lookup performs no validation by design
        — the one strict choke point is parse_schema_map itself, and no
        third parsing-helper layer may sit between the cache and it.
        """
        row = self.conn.execute(
            "SELECT schema_json FROM schema_map_cache"
            " WHERE category=? AND dataset_id=? AND col_fingerprint=?",
            (category, dataset_id, col_fingerprint),
        ).fetchone()
        return row[0] if row else None

    def store_schema_map(
        self, category: str, dataset_id: str, col_fingerprint: str, schema_map: Dict[str, Any]
    ) -> None:
        """
        Upserts one validated schema map — the parse_schema_map output,
        canonical and all-literal by construction (R-1), hence directly
        JSON-serializable — under (category, dataset_id, col_fingerprint).
        Both verdicts are stored (see the table comment in __init__);
        maps that never validated (the SCHEMA_INVALID / GEMMA_ERROR paths
        in harvest_category) are never stored, so a flaky endpoint or an
        unusable reply retries naturally on the next eligible attempt.
        Upsert preserves created_at (first-capture provenance) and bumps
        updated_at; a poisoned row is healed by exactly this overwrite
        when the LLM refresh path stores its fresh validated map.
        """
        now = datetime.now(timezone.utc).isoformat()
        self.conn.execute(
            """
            INSERT INTO schema_map_cache
                (category, dataset_id, col_fingerprint, schema_json, created_at, updated_at)
            VALUES (?, ?, ?, ?, ?, ?)
            ON CONFLICT(category, dataset_id, col_fingerprint) DO UPDATE SET
                schema_json=excluded.schema_json,
                updated_at=excluded.updated_at
            """,
            (category, dataset_id, col_fingerprint, json.dumps(schema_map), now, now),
        )
        self.conn.commit()

    def dataset_row(self, dataset_id: str, category: str) -> Optional[Dict[str, Any]]:
        """The harvested_datasets row for (dataset_id, category), or None."""
        cur = self.conn.execute(
            "SELECT dataset_id, category, rank_source, sha, last_modified, license, status,"
            " records_saved, quarantined, schema_json, attempts, next_eligible_at, updated_at"
            " FROM harvested_datasets WHERE dataset_id=? AND category=?",
            (dataset_id, category),
        )
        row = cur.fetchone()
        return None if row is None else _dataset_row_dict(row)

    def category_rows(self, category: str) -> List[Dict[str, Any]]:
        """
        All harvested_datasets rows for one category (R-9 manifest source),
        read-only, ordered by dataset_id for a stable manifest. Shape is
        identical to dataset_row (shared _dataset_row_dict mapper).
        """
        cur = self.conn.execute(
            "SELECT dataset_id, category, rank_source, sha, last_modified, license, status,"
            " records_saved, quarantined, schema_json, attempts, next_eligible_at, updated_at"
            " FROM harvested_datasets WHERE category=? ORDER BY dataset_id",
            (category,),
        )
        return [_dataset_row_dict(row) for row in cur.fetchall()]

    def rebuild_category_presence(self, category: str, occurrences: List[Tuple[str, str, str, str]]) -> None:
        """
        R-2: rebuild one category's presence ledger from the materialized
        staging set. content_category is a DERIVED cache, never an authority:
        a presence row exists exactly when its content is physically staged in
        that category. Rebuilding also repairs phantom rows (presence claims
        with no physical backing). content_index (split ownership) is NEVER
        rebuilt or purged — split stability across corpus churn is the
        leak-free invariant.
        """
        self.conn.execute("DELETE FROM content_category WHERE category=?", (category,))
        self.conn.executemany(
            "INSERT OR REPLACE INTO content_category"
            " (content_sha256, category, first_source_dataset, first_seen_at)"
            " VALUES (?, ?, ?, ?)",
            occurrences,
        )
        self.conn.commit()

    def close(self):
        self.conn.close()


def _gemma_chat_completion(
    model: str,
    base_url: str,
    api_key: str,
    messages: List[Dict[str, str]],
    timeout: float = GEMMA_TIMEOUT_SECONDS,
) -> str:
    # R-14: `timeout` is the per-call HTTP budget (the task row's
    # "per-call timeout"), applied as urlopen's socket timeout — a
    # PER-OPERATION bound (the connect and each individual read), not
    # a call-level wall-clock deadline. A hung or STALLED local Gemma
    # endpoint (nothing sent for the whole budget) raises (TimeoutError,
    # a socket-level subclass) instead of hanging the call silently; the
    # caller classifies that as a transient GEMMA_ERROR and the R-5
    # backoff matrix applies unchanged. Scope note, honest: an endpoint
    # that keeps trickling bytes (every chunk within the budget) keeps
    # the call open past the budget — each individual read succeeds, so
    # the timeout never fires; the wall-clock cost is then budget x
    # (number of socket operations the endpoint takes), the same
    # exposure the pre-R-14 serial code had at this site. Also honest:
    # the socket timeout covers connection and read; a pathological
    # DNS-resolution stall is bounded by the OS resolver (not by
    # Python's socket timeout) — the documented default endpoint is
    # localhost, where DNS is not in the path. Discovery and preview
    # streams keep their own transport semantics (hub / datasets stack)
    # exactly as in the serial baseline — this knob governs the Gemma
    # HTTP calls only.
    body = json.dumps(
        {
            "model": model,
            "temperature": 0.0,
            "response_format": {"type": "json_object"},
            "messages": messages,
        }
    ).encode("utf-8")

    req = urllib.request.Request(
        url=f"{base_url.rstrip('/')}/chat/completions",
        data=body,
        headers={
            "Content-Type": "application/json",
            "Authorization": f"Bearer {api_key}",
        },
        method="POST",
    )

    with urllib.request.urlopen(req, timeout=timeout) as resp:
        data = json.loads(resp.read().decode("utf-8"))
    return data["choices"][0]["message"]["content"]


def ask_gemma_schema_map(
    dataset_id: str,
    category: str,
    modality: str,
    sample_rows: List[Dict[str, Any]],
    model: str,
    base_url: str,
    api_key: str,
    timeout: float = GEMMA_TIMEOUT_SECONDS,
) -> Dict[str, Any]:
    compact_samples = [{k: str(v)[:350] for k, v in row.items()} for row in sample_rows[:3]]
    user_msg = (
        f"Target Category: {category} (modality: {modality})\n"
        f"Dataset ID: {dataset_id}\n"
        f"Sample Rows:\n{json.dumps(compact_samples, indent=2)}"
    )
    preview_columns = sorted({key for row in sample_rows[:3] for key in row})
    system_msg = {"role": "system", "content": GEMMA_SCHEMA_PROMPT}

    content = _gemma_chat_completion(
        model, base_url, api_key, [system_msg, {"role": "user", "content": user_msg}], timeout=timeout
    )
    try:
        return parse_schema_map(content, preview_columns)
    except SchemaMapError as exc:
        # Single repair re-prompt: retry once with the concrete validation error appended.
        repair_msg = (
            f"{user_msg}\n\n"
            f"Your previous reply was rejected by the schema validator:\n{exc}\n\n"
            "Reply again with ONLY the corrected JSON object (no prose, no markdown fences), "
            "using only column names that appear in the sample rows, boolean true/false values, "
            "and null for absent columns."
        )
        repaired = _gemma_chat_completion(
            model, base_url, api_key, [system_msg, {"role": "user", "content": repair_msg}], timeout=timeout
        )
        try:
            return parse_schema_map(repaired, preview_columns)
        except SchemaMapError as exc2:
            raise SchemaMapError(f"schema map invalid after repair attempt: {exc2}") from exc2


def _column_fingerprint(columns: Iterable[str]) -> str:
    """
    R-13 (Opt-1): the schema-map cache key fragment for a dataset's preview
    columns — the sorted column-name union serialized as a canonical JSON
    array (the Opt-1 "tuple(sorted(preview_columns))" key, in a form a
    SQLite TEXT column can hold).

    Encoding choice, documented for the auditor: a JSON array is
    order-stable (sorted input — column order in the source rows never
    changes the key) and delimiter-collision-free (a naive ",".join would
    key the distinct column sets {"a,b", "c"} and {"a", "b,c"} identically
    as "a,b,c"; the array form cannot collide because JSON string
    quoting is unambiguous). It is deliberately NOT derived
    from the upstream dataset revision: the cache's whole point is that
    an upstream (sha, last_modified) change with UNCHANGED column names
    reuses the cached verdict — the sha-driven machinery (R-5
    eligibility, R-2 staging purge, record-level sha stamps) and the R-3
    harvest-site re-validation stay authoritative for everything the
    column names do not determine.
    Also deliberately absent from the key (R-16, carried R-11 audit
    (c)): `seq_len`/`max_chars`. The cached verdict is
    column-determined; the record-size budget is applied POST-hit
    (normalize_row's max_chars argument at the row loop), so a budget
    change re-filters rows without re-buying the LLM verdict the cache
    already holds.
    """
    return json.dumps(sorted(columns))


# P1-7 (remediation report, "Invalidate settled decisions when inputs or
# policy change"): the schema-map cache key now composes the column union
# with the OTHER inputs the schema decision actually consumed — the
# resolved stream shape (split/config), the preview rows' feature types,
# the model identity, and the prompt text. The old design comment
# ("deliberately no prompt-version in the key") is SUPERSEDED by the
# report: a verdict that reused a rejection after values, types, splits,
# model, prompt or modality changed is exactly the stale-decision class
# the report closes. Bumping SCHEMA_CACHE_FINGERPRINT_VERSION (or any
# input change) invalidates every cached verdict once — the recovery is
# one LLM consultation per affected dataset, the cost the old decision
# optimized for; the new decision prioritizes never serving a verdict
# whose inputs moved. The keys remain sha/last_modified-free (R-13's
# core: a version bump with unchanged shape reuses the verdict; the
# R-5 eligibility and R-3 re-validation stay authoritative for content).
SCHEMA_CACHE_FINGERPRINT_VERSION = 2


def _preview_feature_types(preview_rows: List[Dict[str, Any]]) -> List[List[str]]:
    """
    The (column, value-type-name) pairs observed across a dataset's
    preview rows — the feature-shape component of the P1-7 schema-cache
    fingerprint. Sorted for order stability; type NAMES only (the type
    object itself is not JSON-serializable and str/repr is unstable).
    """
    pairs = {
        (str(key), type(value).__name__)
        for row in preview_rows
        if isinstance(row, dict)
        for key, value in row.items()
    }
    return [[name, type_name] for name, type_name in sorted(pairs)]


def _schema_cache_fingerprint(
    columns: Iterable[str],
    feature_types: List[List[str]],
    split: str,
    config: Optional[str],
    model: str,
) -> str:
    """
    The P1-7 composite schema-cache key: version tag + sorted column
    union + observed feature types + resolved stream shape (split,
    config) + model identity + the prompt text's hash. Collision-safe
    by construction (the payload is a canonical JSON document, hashed);
    the "v2:" prefix keeps composite keys distinguishable from the
    legacy column-array keys (which simply miss and are re-consulted
    once — the deliberate invalidation).
    """
    payload = [
        SCHEMA_CACHE_FINGERPRINT_VERSION,
        sorted(columns),
        feature_types,
        str(split),
        None if config is None else str(config),
        str(model),
        hashlib.sha256(GEMMA_SCHEMA_PROMPT.encode("utf-8")).hexdigest()[:16],
    ]
    digest = hashlib.sha256(json.dumps(payload, sort_keys=True).encode("utf-8")).hexdigest()
    return f"v2:{digest}"


def slice_python_functions(source_code: str, max_lines: int = 40) -> List[Tuple[str, str]]:
    """
    Extracts standalone TOP-LEVEL Python functions as (header, full_code)
    pairs within NCM window bounds.

    R-10 (M-1) semantics, superseding the decorator-dropping, sync-only
    baseline:

    - DECORATORS are included in full_code: the slice starts at the FIRST
      decorator's line (verified on CPython 3.14: a decorator node is
      anchored at its EXPRESSION's first token, which sits on the '@' line
      for every ordinary spelling — plain, stacked, and multi-line call
      arguments like '@functools.wraps(\\n    fn\\n)'). The one exotic
      spelling whose expression starts on a LATER line — '@' followed by a
      line-broken parenthesized expression, e.g. '@(\\n    staticmethod\\n)'
      — anchors BELOW its '@'; it is detected (no '@' at or before the
      expression token on its own line) and corrected by scanning up to
      the closest '@'-opening line, so the decorator's '@' is never
      clipped. Lines between an '@' and its expression belong to the same
      logical line, so that closest '@'-initial line is exactly this
      decorator's.
    - HEADER deliberately EXCLUDES decorator lines (documented decision,
      flagged for audit): the header is the def line through the docstring
      — the contract/natural-language side of the header->code pair —
      while the decorator is runtime plumbing that belongs to the CODE the
      model must produce, and full_code keeps it, so no semantic content
      is lost from the corpus. The decorators + header therefore remain
      a strict prefix of full_code; the header itself anchors at the
      `def` line and excludes decorator lines by the documented decision,
      and undecorated functions are byte-identical to pre-R-10 behavior
      on sources free of \\f/\\v/\\x1c-class page terminators (the RC2
      row-split correction: those are not line breaks to the tokenizer,
      which pre-R-10's splitlines over-split).
    - ASYNC: ast.AsyncFunctionDef is handled identically to
      ast.FunctionDef (await / async-with bodies slice the same way).
    - WINDOW BOUNDS: the 4 <= span <= max_lines line window counts
      DECORATOR lines, consistently with full_code including them (a
      38-line def with a 2-line decorator sits exactly at the default
      max_lines=40 boundary; 39 def lines + 2 decorator lines = 41 is
      excluded).
    - TOP-LEVEL ONLY (explicit policy, audit M-1): only module-level defs
      are sliced. Class methods and functions nested inside other
      functions/classes are intentionally skipped — they typically depend
      on enclosing-scope state (self, closures, class attributes) and so
      are not standalone header->code training units.
    """
    try:
        # F2 site 5 (LEVER-GUARD-1 iter-2, owner option (a)): the same
        # local suppression idiom as the payload-analysis sites — an
        # invalid-escape source must not leak a <unknown>:N SyntaxWarning
        # from this STATIC parse on the production slicing path. The
        # except SyntaxError outcome is byte-identical (the warning never
        # altered the parse result; suppression, zero behavior change).
        with warnings.catch_warnings():
            warnings.simplefilter("ignore", SyntaxWarning)
            tree = ast.parse(source_code)
    except SyntaxError:
        return []

    # R-10 iter-3 (QAQC F1): the row split must mirror CPython's
    # TOKENIZER line model exactly — source lines break on \r\n, bare \r,
    # and \n (ast linenos increment on all three) but NOT on \f / \v /
    # \x1c…. str.splitlines() OVER-splits: it also breaks on \f etc.,
    # desynchronizing rows from ast linenos — a form-feed page break
    # between two functions silently dropped one record
    # (qa_qc/reports/R-10_iter1_ff_probe.py). The iter-2 attempt
    # (split("\n") + rstrip("\r")) UNDER-split: bare \r IS a line break
    # to the tokenizer but not to split("\n"), so CR-only sources
    # regressed to the same silent-loss class — decorated CR-only
    # sources lost their record entirely (qa_qc/reports/
    # R-10_iter2_qa.md, finding F1). re.split below matches the
    # tokenizer exactly: \f never splits (the ff fix preserved), bare
    # \r splits again (the F1 regression fixed), and \r\n is consumed
    # as ONE terminator — byte-identical output to the original
    # splitlines for LF and CRLF sources, so record content hashes
    # (split ownership, dedup, presence) do not shift.
    lines = re.split(r"\r\n|\r|\n", source_code)
    results = []
    for node in tree.body:
        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)) and node.body:
            if node.decorator_list:
                # decorator_list is source-ordered: [0] is the topmost '@'.
                first_dec = node.decorator_list[0]
                start = min(first_dec.lineno, node.lineno) - 1
                # Exotic '@' spelling correction (see docstring): the
                # expression token is NOT preceded by '@' on its own line,
                # so the '@' line sits above — pull the start back to it.
                if "@" not in lines[first_dec.lineno - 1][: first_dec.col_offset]:
                    j = first_dec.lineno - 2
                    while j >= 0 and not lines[j].lstrip().startswith("@"):
                        j -= 1
                    if j >= 0:
                        start = j
            else:
                start = node.lineno - 1
            end = node.end_lineno
            if 4 <= (end - start) <= max_lines:
                body_start = node.body[0].lineno - 1
                if (
                    isinstance(node.body[0], ast.Expr)
                    and isinstance(node.body[0].value, ast.Constant)
                    and isinstance(node.body[0].value.value, str)
                ):
                    body_start = node.body[0].end_lineno
                # Header anchors at the DEF line (decorators excluded by
                # the documented decision above), not at the slice start.
                header = "\n".join(lines[node.lineno - 1 : body_start]).strip()
                full_code = "\n".join(lines[start:end]).strip()
                if header and body_start < end:
                    results.append((header, full_code))
    return results


# ---------------------------------------------------------------------------
# R-11 (M-2): per-category `seq_len` -> record-size budget (max_chars).
#
# The pre-R-11 `max_chars: int = 1200` was ONE hardcoded budget for every
# category while categories.yaml carried a per-category `seq_len` that no
# code read (dead config, M-2: operators tuned a key that did nothing).
# R-11 wires the key: the budget is now DERIVED from the category's
# seq_len with the formula below, clamped into a band chosen so a
# pathological-but-valid value can neither turn the oversize filter into
# a guaranteed zero-yield gate (the C-3 failure class) nor stage
# unbounded blobs:
#
#   max_chars(seq_len) = clamp(seq_len * CHARS_PER_SEQ_TOKEN,
#                              MAX_CHARS_FLOOR, MAX_CHARS_CAP)
#
# - CHARS_PER_SEQ_TOKEN = 4: the classic tokenization heuristic — one
#   model token averages roughly four characters for English prose and
#   source code (the two modalities this harvester stages). seq_len is
#   the TARGET sequence length of the downstream NCM training run, so
#   the budget that keeps one record inside one training sequence is
#   approximately seq_len tokens * 4 chars/token.
# - MAX_CHARS_FLOOR = 200: a record under ~200 chars cannot hold a
#   meaningful header+code pair; the floor exists so a tiny-but-valid
#   seq_len (e.g. 1) degrades to "drop most rows" instead of "drop ALL
#   rows" — the oversize filter must never become a silent 100% filter.
# - MAX_CHARS_CAP = 8000: one record stays under ~2k tokens of JSONL
#   payload; the cap bounds corpus line size (compaction reads whole
#   staging files) for configs that set an enormous seq_len. Values
#   between the floor's seq_len (50) and the cap's (2000) are taken
#   verbatim — the clamps are documented safety rails, not tunables.
# - DEFAULT_SEQ_LEN = 300: a config OMITTING the key derives
#   300 * 4 = 1200 = the old hardcoded max_chars, so KEYLESS configs
#   keep the pre-R-11 budget EXACTLY. That parity is keyless-ONLY:
#   the SHIPPED categories.yaml sets seq_len: 256 on all seven
#   categories, so every category's effective budget is 1024, and
#   targets of 1025-1200 chars (or header+target above
#   1024 * 1.5 = 1536, normalize_row's secondary threshold — the
#   generic path; the python raw-code path budgets the sliced
#   full_code, no secondary threshold) that the old 1200 budget kept
#   are now DROPPED — a deliberate corpus-shape
#   tightening to the 256-token training length, not a compatibility
#   no-op. (Keyless parity is also why seq_len/verifier are
#   optional-with-defaults rather than required — see
#   validate_config's recorded decisions.)
# ---------------------------------------------------------------------------

CHARS_PER_SEQ_TOKEN = 4
MAX_CHARS_FLOOR = 200
MAX_CHARS_CAP = 8000
DEFAULT_SEQ_LEN = 300


def derive_max_chars(seq_len: Any) -> int:
    """
    R-11 (M-2): the per-category record-size budget derived from the
    category's `seq_len` config key. Formula and clamps: see the block
    comment above. Raises ValueError naming the offending value on
    anything but a positive int — validate_config is the loud gate on
    the run() path; direct callers get the same loud failure instead
    of a silent default.
    """
    if isinstance(seq_len, bool) or not isinstance(seq_len, int) or seq_len < 1:
        raise ValueError(f"seq_len must be a positive integer, got {seq_len!r}")
    return max(MAX_CHARS_FLOOR, min(MAX_CHARS_CAP, seq_len * CHARS_PER_SEQ_TOKEN))


# ---------------------------------------------------------------------------
# LIVE-1 + LIVE-3: markdown code-fence stripping at the normalize_row input
# boundary.
#
# Instruction-style datasets (live evidence: flytech/python-codes-25k,
# live/LIVE_RUN_NOTES.md finding 2) store their code inside a wrapping
# markdown fence. Pre-LIVE-1, normalize_row passed the fence text straight
# to the record and to the python_ast freshness check, whose ast.parse
# raised "SyntaxError: invalid syntax (<unknown>, line 1)" on the opening
# backticks and quarantined every fenced record (130 in the 2026-11-29
# smoke; the dataset ended HARVESTED_EMPTY). The fence is removed exactly
# once, HERE — the single choke point — so the raw path, the raw-code-file
# slicing path, the freshness verifier, and the sha256(full_code) content
# hash all see the same clean text. The AST slicer, the verifier, the
# schema parser, and the record schema are untouched: this is input
# normalization, not a verifier change.
#
# LIVE-3 (live/LIVE_RUN_NOTES.md finding 1, 2026-11-30 LIVE-2 production
# run): of the 2,712 quarantined python records, 499 carry a fenced block
# PRECEDED BY PROSE ("To solve this, define a function:\n```python\n...").
# When no pure wrapping pair is found, the helper now extracts the body of
# the FIRST fenced block anywhere in the text; text with no opener+closer
# pair at all (2,213 prose-only / broken records) stays byte-identical and
# remains quarantined. The pure wrapping pair still wins when both rules
# apply — LIVE-1 behavior is unchanged.
# ---------------------------------------------------------------------------

# Opening fence line: optional leading whitespace, exactly three backticks,
# an optional language tag from the [A-Za-z0-9_+.#-] charset (covers
# `python`, `python3`, `py`, `c++`, `c#`, `obj-c`, `.bash`, ...), optional
# trailing whitespace. Anything else on the line (e.g. `print("```")` — code
# BEFORE the backticks) disqualifies it: only a bare fence line opens.
_FENCE_OPEN_RE = re.compile(r"^\s*```[A-Za-z0-9_+.#-]*\s*$")
# Closing fence line: exactly three backticks and nothing but whitespace.
_FENCE_CLOSE_RE = re.compile(r"^\s*```\s*$")
# The R-10 tokenizer-mirroring line split (slice_python_functions uses the
# same pattern): \r\n and bare \r are line breaks; \f/\v-class page
# terminators deliberately are not.
_ROW_LINE_SPLIT_RE = re.compile(r"\r\n|\r|\n")


def _strip_code_fence(text: str) -> str:
    """
    LIVE-1: removes ONE wrapping markdown code-fence pair from `text`.
    LIVE-3: when no wrapping pair is found, extracts the body of the FIRST
    fenced block anywhere in the text instead.

    Rule order (LIVE-3 keeps LIVE-1 first):

    1. Wrapping pair: the FIRST non-blank line matches _FENCE_OPEN_RE
       AND the LAST non-blank line matches _FENCE_CLOSE_RE. Blank lines
       before the opening and after the closing are ignored. Only the pair
       is removed — a triple-backtick line inside the body survives. This
       rule WINS when it and rule 2 both apply (back-to-back fenced blocks
       therefore keep the LIVE-1 wrapping behavior).
    2. First fenced block (LIVE-3): otherwise the lines are scanned in
       order for the FIRST line matching _FENCE_OPEN_RE, then for the NEXT
       line after it matching _FENCE_CLOSE_RE. Both found -> the body
       between them is returned. Prose before (or after) the block is
       dropped, which is what makes prose-preceded rows harvestable.
    3. No opener, or opener with no closing line after it -> the input is
       returned BYTE-IDENTICAL (no newline normalization, no trimming, same
       object content), so prose-only targets and their content hashes are
       untouched by this normalization.

    A bare ``` line matches BOTH regexes: the first bare ``` opens and the
    next ``` closes (rule 2). A line with anything besides optional
    whitespace and the fence/tag never matches either regex — code before
    or after the backticks (`print("```")`, `s = "```"`) is never a fence
    line, so fence text inside string literals can never open or close a
    block. When a block IS extracted, \\r\\n and \\r are normalized to \\n
    (the split/join below does this for free), the body is
    .strip("\\n")-ed — leading/trailing blank lines go, INTERNAL
    indentation is preserved — and an empty body returns "" (the caller
    then yields no record, the same as an empty target). Degenerate
    single-line input whose only non-blank line is a bare ``` matches both
    regexes (the open tag is optional) and is treated as an empty fenced
    block -> "". A one-line "```python" (open-tag only, no closer) is NOT
    a pair and is returned unchanged.

    Pure function: reads no globals, writes nothing, raises nothing on
    str input; idempotent on already-unfenced text (the extracted body
    re-enters rule 3 as a byte-identical no-op).
    """
    lines = _ROW_LINE_SPLIT_RE.split(text)
    open_idx = next((i for i, line in enumerate(lines) if line.strip()), None)
    if open_idx is not None and _FENCE_OPEN_RE.match(lines[open_idx]):
        close_idx = next(
            (i for i in range(len(lines) - 1, -1, -1) if lines[i].strip()), None
        )
        if close_idx is not None and _FENCE_CLOSE_RE.match(lines[close_idx]):
            return "\n".join(lines[open_idx + 1 : close_idx]).strip("\n")
    # LIVE-3: no pure wrapping pair — the first opener line anywhere in the
    # text opens a block; the NEXT closer line after it closes it. A blank
    # line can never match either regex, so scanning every line (not just
    # the non-blank ones) is equivalent and keeps the scan simple.
    first_open = next(
        (i for i, line in enumerate(lines) if _FENCE_OPEN_RE.match(line)), None
    )
    if first_open is None:
        return text
    block_close = next(
        (i for i in range(first_open + 1, len(lines)) if _FENCE_CLOSE_RE.match(lines[i])),
        None,
    )
    if block_close is None:
        return text
    return "\n".join(lines[first_open + 1 : block_close]).strip("\n")


def normalize_row(
    row: Dict[str, Any],
    category: str,
    dataset_id: str,
    schema_map: Dict[str, Any],
    # R-11: the default is derive_max_chars(DEFAULT_SEQ_LEN) = 1200 —
    # the pre-R-11 hardcoded budget, now derived (see the R-11 block
    # above). The harvest row loop always passes the category's
    # seq_len-derived value explicitly; the default covers direct
    # callers and keeps their behavior byte-identical.
    max_chars: int = derive_max_chars(DEFAULT_SEQ_LEN),
) -> List[Dict[str, Any]]:
    # Defensive coercion: normalize_row may be called with raw untrusted schema
    # dicts (e.g. stringified booleans / "null" column names from the LLM).
    target_col = _coerce_llm_column_lenient(schema_map.get("target_col"))
    header_col = _coerce_llm_column_lenient(schema_map.get("header_col"))
    test_col = _coerce_llm_column_lenient(schema_map.get("test_col"))
    is_raw_code_file = _coerce_llm_bool_lenient(schema_map.get("is_raw_code_file", False))

    if not target_col or target_col not in row:
        return []

    # LIVE-1/LIVE-3: markdown code fences are removed at this single
    # choke point, BEFORE both the raw-code-file slicing path and the
    # record construction below, so the sliced records, the stored
    # full_code, the freshness check, and sha256(full_code) all see the
    # same clean text. A pure wrapping pair is stripped first (LIVE-1);
    # otherwise the body of the FIRST fenced block is extracted (LIVE-3).
    # Text with no opener+closer pair passes through byte-identical (the
    # helper is a no-op there). An empty block strips to "" and returns []
    # exactly like an empty target.
    raw_target = _strip_code_fence(str(row[target_col] or "").strip())
    if not raw_target:
        return []

    if category == "python" and is_raw_code_file:
        out = []
        for hdr, full_code in slice_python_functions(raw_target):
            if len(full_code) <= max_chars:
                out.append(
                    {
                        "domain": category,
                        "header": hdr,
                        "full_code": full_code,
                        "unit_tests": [],
                        "source_dataset": dataset_id,
                    }
                )
        return out

    header = str(row.get(header_col, "") or "").strip() if header_col else ""
    if len(raw_target) > max_chars or (len(header) + len(raw_target)) > max_chars * 1.5:
        return []

    raw_tests = row.get(test_col, []) if test_col else []
    if isinstance(raw_tests, str):
        tests = [raw_tests] if raw_tests.strip() else []
    elif isinstance(raw_tests, list):
        tests = [str(t) for t in raw_tests if str(t).strip()]
    else:
        tests = []

    return [
        {
            "domain": category,
            "header": header,
            "full_code": raw_target,
            "unit_tests": tests,
            "source_dataset": dataset_id,
        }
    ]


# ---------------------------------------------------------------------------
# EXEC-1A (stage D, owner decision 2026-12-12): TEST-PAYLOAD CLASSIFICATION.
#
# Measured corpus basis (architect census, full train views, 2026-12-11):
# 98.3% of records carry unit_tests == []; 395 carry stringified I/O-pair
# dicts; 78 carry JSON specs; ZERO carry executable pytest-style code. The
# Corpus Architect's min_test_pass_rate criterion stays unsatisfied-with-
# evidence until an executed-test verifier exists (CA HARVEST_HANDOFF §4.1
# rule (c)); this classifier plus the per-dataset census (see the row loop
# and _category_manifest_entries below) ship the MEASUREMENT surface before
# any executor (stage B) is built.
#
# THE DEFINING SAFETY FENCE — ZERO EXECUTION: nothing harvested is ever run,
# imported, or compiled here. classify_test_payload is a pure total function
# over the record's unit_tests strings whose only analysis primitives are
# ast.literal_eval and ast.parse, both STATIC (literal_eval evaluates
# literal expressions only; parse builds a syntax tree — neither compiles or
# executes). No compile/exec/eval/subprocess exists on this path; pinned by
# tests/test_exec1a_payload_census.py (a payload string that would write a
# file if executed leaves no such file behind, and the module AST shows the
# only .compile calls remain re.compile).
# ---------------------------------------------------------------------------

# The five census classes in classification precedence order (E1). The tuple
# is also the recorded census key set: every test_payload_census carries ALL
# FIVE counts including explicit zeros (the duplicate_of_provider
# explicit-zero idiom, KAGGLE-3), so consumers read a measured 0 and never a
# missing signal.
TEST_PAYLOAD_CLASSES: Tuple[str, ...] = (
    "absent",
    "io_pairs",
    "executable_code",
    "spec",
    "other",
)

# Import/ImportFrom roots that count as a test marker (E1 rule 3).
_TEST_PAYLOAD_MODULE_ROOTS = frozenset({"unittest", "pytest"})

# Exception family one payload element raises on the static parse probes.
# The ordinary cases are ValueError/SyntaxError (E1 — malformed literals,
# bad syntax, null bytes); RecursionError/MemoryError cover the pathological
# nesting the parser reports past its depth budget on some inputs and
# TypeError guards a non-text value reaching the parser despite the str
# coercion below. Caught PER ELEMENT only — a failed element simply fails
# that element's membership test; the classifier never propagates.
_PAYLOAD_PARSE_ERRORS = (ValueError, SyntaxError, RecursionError, MemoryError, TypeError)


def _test_payload_marker_in_tree(tree: ast.AST) -> bool:
    """
    One parsed payload element contains an E1-rule-3 test marker: a
    FunctionDef whose name starts with "test_", any Assert node, or an
    absolute Import/ImportFrom whose root module is unittest/pytest
    (submodules included: "unittest.mock" matches "unittest").

    HEURISTIC, not a verifier: markers are STRUCTURAL AST facts, so test-
    looking TEXT inside a string constant (a dict value like
    "{'input': 'import pytest', ...}") never matches — which is exactly why
    the all-io_pairs payload wins the io-vs-code precedence even when its
    values carry code-shaped text (E8 conflict pin).
    """
    for node in ast.walk(tree):
        if isinstance(node, ast.Assert):
            return True
        if isinstance(node, ast.FunctionDef) and node.name.startswith("test_"):
            return True
        if isinstance(node, ast.Import):
            for alias in node.names:
                if alias.name.partition(".")[0] in _TEST_PAYLOAD_MODULE_ROOTS:
                    return True
        elif isinstance(node, ast.ImportFrom):
            if (
                not node.level
                and node.module
                and node.module.partition(".")[0] in _TEST_PAYLOAD_MODULE_ROOTS
            ):
                return True
    return False


def classify_test_payload(unit_tests: List[str]) -> str:
    """
    Classify one record's unit_tests payload into a TEST_PAYLOAD_CLASSES
    member (EXEC-1A). PURE, TOTAL (never raises), DETERMINISTIC, and ZERO-
    EXECUTION — the payload is only ever statically analyzed.

    Precedence (first match wins, exactly):
      1. "absent"          — the list is empty (None coerces to empty).
      2. "io_pairs"        — EVERY element, stripped, ast.literal_evals to a
                             dict containing BOTH the "input" and "output"
                             keys.
      3. "executable_code" — ANY element ast.parses as Python AND contains a
                             test marker (see _test_payload_marker_in_tree:
                             a FunctionDef named test_*, an Assert node, or
                             an Import/ImportFrom of unittest/pytest).
      4. "spec"            — EVERY element ast.literal_evals to a dict or a
                             list (an all-io_pairs payload already returned).
      5. "other"           — everything else.

    Heuristic nature, stated honestly: "executable_code" only means some
    element LOOKS like runnable Python carrying a test marker — whether it
    imports, runs, or passes is UNKNOWN until an executed-test verifier
    exists (EXEC-1 stage B). Likewise an io_pairs dict says nothing about
    whether the pair is executable. Non-str elements are str-coerced per
    the List[str] normalize_row contract (blank elements included, unlike
    normalize_row which filters them — an empty element fails every
    membership test here and lands in "other"). Every per-element parse
    failure is caught (_PAYLOAD_PARSE_ERRORS) and only fails that element's
    membership test; the function never propagates an exception.
    """
    if unit_tests is None:
        elements: List[Any] = []
    elif isinstance(unit_tests, str):
        # Bare-string payload (a single test): one element, not characters.
        # normalize_row applies the same coercion upstream; keeping it here
        # makes the classifier total for direct callers too.
        elements = [unit_tests]
    elif isinstance(unit_tests, (list, tuple)):
        elements = list(unit_tests)
    else:
        elements = [unit_tests]
    if not elements:
        return "absent"

    all_io_pairs = True
    all_literal_containers = True
    any_executable = False
    for element in elements:
        try:
            text = element if isinstance(element, str) else str(element)
        except Exception:
            # Uncoercible element: fails every membership test (totality).
            all_io_pairs = False
            all_literal_containers = False
            continue
        text = text.strip()
        # F2 (EXEC-1B-REFINE; FLAG-3 precision, LEVER-GUARD-1): the two
        # static primitives reach the invalid escape differently —
        # ast.parse builds the tree (CPython 3.14 warns while folding a
        # string constant with an invalid escape) and ast.literal_eval
        # compiles the text in eval mode (same warning) — so a
        # <unknown>:N SyntaxWarning leaks from this STATIC analysis
        # (nothing executes). Suppression is local to the call and
        # ignores only SyntaxWarning — the verdict for every input is
        # unchanged (the warning never altered the parse outcome).
        try:
            with warnings.catch_warnings():
                warnings.simplefilter("ignore", SyntaxWarning)
                literal = ast.literal_eval(text)
        except _PAYLOAD_PARSE_ERRORS:
            literal = None
            literal_ok = False
        else:
            literal_ok = True
        if not (
            literal_ok
            and isinstance(literal, dict)
            and "input" in literal
            and "output" in literal
        ):
            all_io_pairs = False
        if not (literal_ok and isinstance(literal, (dict, list))):
            all_literal_containers = False
        if not any_executable:
            try:
                with warnings.catch_warnings():  # F2, as above
                    warnings.simplefilter("ignore", SyntaxWarning)
                    tree = ast.parse(text)
            except _PAYLOAD_PARSE_ERRORS:
                tree = None
            if tree is not None and _test_payload_marker_in_tree(tree):
                any_executable = True
    if all_io_pairs:
        return "io_pairs"
    if any_executable:
        return "executable_code"
    if all_literal_containers:
        return "spec"
    return "other"


# ---------------------------------------------------------------------------
# R-7 (H-3): freshness / deprecation checking.
#
# DEPRECATED_SYMBOLS is the ONE symbol list for BOTH check paths: the
# external dataset_freshness_auditor call (deprecated_symbols=...) and the
# built-in AST detector below both derive their notion of "deprecated" from
# this single constant, so the two paths can never drift apart again (the
# pre-R-7 asymmetry: the fallback substring-matched "np.int(" while the
# auditor list said "np.int").
#
# "append" was REMOVED (R-7): list.append is modern Python; passing it as a
# deprecated symbol risked mass false-quarantine of ordinary code through
# the external auditor's symbol matching. Verification attempt
# (2026-11-27): dataset_freshness_auditor is NOT installed in this
# environment (ModuleNotFoundError on import; importlib.util.find_spec ->
# None; no distribution in site-packages), so its semantics for "append"
# could not be inspected. Per the remediation-plan default, removal is
# correct. If a future install reveals an intended meaning, re-add it HERE
# only — both paths follow this constant automatically.
# ---------------------------------------------------------------------------

DEPRECATED_SYMBOLS = frozenset({"iteritems", "np.bool", "np.int"})

# Module aliases accepted for dotted deprecated symbols: the spelled form
# "np.bool" also matches "numpy.bool" (and vice versa). Attribute names are
# compared with EXACT equality, so np.int64 / np.bool_ never match the
# shorter np.int / np.bool (no prefix matching — the other pre-R-7 defect).
_NUMPY_MODULE_ALIASES = frozenset({"np", "numpy"})


def _deprecated_symbol_patterns() -> Tuple[Dict[str, frozenset], frozenset]:
    """
    Derives the AST matching patterns from DEPRECATED_SYMBOLS so the
    built-in detector and the external-auditor symbol list are identical by
    construction (single source of truth).

    Returns (dotted, bare):
      dotted — attr name -> accepted module aliases ("bool" -> {"np", "numpy"})
      bare   — bare method names matched on CALL receivers ("iteritems")
    """
    dotted: Dict[str, set] = {}
    bare: set = set()
    for symbol in DEPRECATED_SYMBOLS:
        if "." in symbol:
            module_name, attr = symbol.split(".", 1)
            aliases = dotted.setdefault(attr, set())
            # Either spelled alias form ("np." / "numpy.") enables both.
            if module_name in _NUMPY_MODULE_ALIASES:
                aliases.update(_NUMPY_MODULE_ALIASES)
            else:
                aliases.add(module_name)
        else:
            bare.add(symbol)
    return ({attr: frozenset(aliases) for attr, aliases in dotted.items()}, frozenset(bare))


def _python_deprecation_reasons(full_code: str) -> List[str]:
    """
    R-7 (H-3): AST-based deprecation detection for python-family records.

    Walks the parsed module for ACTUAL code references — ast.Attribute
    nodes like np.bool / numpy.int (in an assignment, a call, a return, or
    any other reference) and ast.Call nodes whose func is a `.iteritems`
    attribute — so strings, comments, and docstrings never trigger a
    quarantine (probe P3). Longer attribute names never match by prefix:
    np.int64 / np.bool_ pass. Bare ast.Name matching is deliberately
    excluded: a deprecated name imported directly (`from numpy import
    bool`) is indistinguishable at use sites from the builtin, so matching
    bare Names would quarantine ordinary code.

    Parse-reuse note: the raw-code-file path (slice_python_functions)
    parses the WHOLE source file per row, while this checker parses each
    record's already-sliced full_code — a different (subset) text — and
    records are plain JSON-serializable dicts flowing into staging, so
    there is no clean plumbing path for the tree. We deliberately accept
    the second (cheap, per-function) parse rather than contort the record
    schema (flagged: simplicity chosen over reuse, per plan §3 R-7).

    Returns reasons sorted by (line, symbol) — deterministic; each reason
    carries the offending symbol plus its line number. Unparseable code
    returns a single SyntaxError reason (existing quarantine behavior).
    """
    try:
        # F2 site 6 (LEVER-GUARD-1 iter-2, owner option (a)): as site 5 —
        # the local SyntaxWarning ignore on the python-freshness parse.
        # Zero behavior change: unparseable code keeps returning its
        # single SyntaxError reason, and a valid parse is identical with
        # or without the warning (the constant keeps its backslash).
        with warnings.catch_warnings():
            warnings.simplefilter("ignore", SyntaxWarning)
            tree = ast.parse(full_code)
    except SyntaxError as exc:
        return [f"SyntaxError: {exc}"]
    dotted, bare = _deprecated_symbol_patterns()
    hits: List[Tuple[int, str]] = []
    for node in ast.walk(tree):
        if isinstance(node, ast.Attribute):
            aliases = dotted.get(node.attr)
            if (
                aliases is not None
                and isinstance(node.value, ast.Name)
                and node.value.id in aliases
            ):
                hits.append((node.lineno, f"{node.value.id}.{node.attr}"))
        elif isinstance(node, ast.Call):
            if (
                isinstance(node.func, ast.Attribute)
                and node.func.attr in bare
            ):
                hits.append((node.lineno, f".{node.func.attr}()"))
    hits.sort()
    return [f"Deprecated API pattern: {symbol} at line {lineno}" for lineno, symbol in hits]


def _freshness_python_ast(record: Dict[str, Any]) -> Tuple[bool, List[str]]:
    """python / power_systems strategy: external auditor when installed, AST detector otherwise."""
    if HAS_FRESHNESS_AUDITOR:
        status, reasons = audit_python_record(
            record,
            deprecated_symbols=DEPRECATED_SYMBOLS,
            run_strict_deprecation_check=False,
        )
        return (status == "FRESH"), reasons
    reasons = _python_deprecation_reasons(str(record.get("full_code", "") or ""))
    return (not reasons), reasons


def _freshness_java_external(record: Dict[str, Any]) -> Tuple[bool, List[str]]:
    """
    java strategy: the external auditor when installed. Known gap (owned by
    the external package's availability, unchanged pre-R-7 behavior): there
    is no built-in java fallback, so java records pass freshness when
    dataset_freshness_auditor is absent.
    """
    if HAS_FRESHNESS_AUDITOR:
        status, reasons = audit_java_record(record)
        return (status == "FRESH"), reasons
    return True, []


def _freshness_passthrough(record: Dict[str, Any]) -> Tuple[bool, List[str]]:
    return True, []


# ---------------------------------------------------------------------------
# EXEC-1B (stage B, owner decision 2026-12-12): I/O-HARNESS EXECUTION
# VERIFIER — OPT-IN via the category `verifier: python_io_exec` config
# spelling. No FRESHNESS_STRATEGIES default routes any category here.
#
# WHAT IT DOES: for records whose unit_tests payload classifies as
# io_pairs (the EXEC-1A classifier — the routing decision lives HERE, in
# the strategy, so the census never changes), the harness re-parses the
# pairs, writes full_code + a FIXED harness driver + the pair INPUTS
# (never the expected outputs — those stay in the parent) into a fresh
# per-record temp dir, and executes ONE bounded child per record
# ([sys.executable, -I, -B, driver.py, candidate.py, inputs.json],
# minimal scrubbed env, cwd = the isolated dir, one wall-clock budget
# for the whole record), comparing normalized stdout against the pair's
# expected output. ALL pairs match -> FRESH;
# any mismatch, non-zero exit, crash, or timeout -> QUARANTINE with
# bounded reasons. The corpus pairs can be NOISY — a mismatch is a
# legitimate fail, never special-cased (owner posture, 2026-12-12).
# Non-io payloads (absent/spec/executable_code/other) pass through
# (True, []) with ZERO execution attempt: the verifier judges only what
# it can execute; the EXEC-1A census plus the CA min_test_pass_rate
# rule (c) keep the criterion honest for everything else.
#
# SECURITY POSTURE (B12) — READ BEFORE RELYING ON THIS:
# The DEFAULT v1 posture — a same-OS subprocess plus the static AST
# pre-gate — is a BLAST-RADIUS LIMITATION, NOT A SECURITY BOUNDARY. The
# owner accepted this v1 residual-risk posture on 2026-12-12; it remains
# the truthful statement for the process backend (the default).
#
# EXEC-1C (owner decision 2026-12-14 "WSL2 Ubuntu backend") SHIPPED the
# stage-C strong-isolation backend, OPT-IN via GEMMA_EXEC1C_BACKEND
# (unset/empty/process -> v1 process backend; wsl2 -> WSL2; anything
# else -> a bounded RuntimeError, never a fallback) + GEMMA_EXEC1C_DISTRO
# (default Ubuntu). Security posture, wsl2 backend:
#   - VM BOUNDARY: WSL2 runs a Linux kernel in a Hyper-V VM, separate
#     from the Windows host.
#   - PER-RECORD SANDBOX inside the VM: bubblewrap --unshare-all (user /
#     mount / net / pid / ipc / uts namespaces) + --die-with-parent +
#     --new-session; only read-only system binds (/usr /lib /lib64 /bin
#     /etc/alternatives /etc/ld.so.cache), a private /proc /dev /tmp,
#     and the per-record /work (rw); NO /mnt/c, NO /home, NO network;
#     --clearenv + a minimal PATH; -I -B. A fail-closed preflight
#     (bwrap --version + python3 resolution, cached per distro) raises
#     a bounded RuntimeError on any gap — it never falls back.
#   - RESOURCE BOUNDS: prlimit --as/--nproc inside the sandbox, the 10 s
#     record budget enforced by the inner `timeout --kill-after=1`
#     (124/137 map to the timeout verdict), and an outer budget+2 s
#     hard stop in the parent.
#   - RESIDUAL RISK (wsl2): the Linux kernel/user-namespace attack
#     surface inside the VM (an escape lands in the Ubuntu VM, not on
#     the Windows host); the distro and its Python must be trusted;
#     wsl.exe launch latency (~200 ms) counts against the record
#     budget; the static pre-gate still runs FIRST as defense in depth.
#
# EXEC-1B-BATCH co-residence residual (owner decision 2026-12-14): the
# candidate now runs IN-PROCESS in the same child as the fixed driver
# (one child per record). Mitigations, all three binding: expected
# outputs stay in the PARENT (never written into the child's inputs
# file); each pair runs in fresh globals + a fresh __builtins__ copy +
# redirected stdio; and the pre-gate gains _IO_EXEC_FORBIDDEN_ATTRS —
# the frame/introspection attribute names (sys._getframe, .f_globals,
# sys.settrace, ...) whose frame-walk path could otherwise reach the
# driver's state from inside a pair. Still a heuristic, not a boundary;
# the EXEC-1C wsl2 backend (opt-in above) is the strong-isolation
# answer for the co-residence residual; the process backend keeps it
# as owner-accepted residual risk.
# The pre-gate is a HEURISTIC:
# evasive harvested code can still reach capability surface the gate
# does not see (reachable object graphs through allowed modules without
# dunder syntax, runtime-built names deferring the check to exec-time,
# or hostile data smuggled through the pair inputs themselves — the
# gate reviews SOURCE STRUCTURE, not runtime behavior). If the gate is
# evaded, the child acts as THIS process's user: the minimal scrubbed
# env and -I isolation shrink the inherited surface (no user secrets in
# the environment, no PYTHONPATH, no user site-packages), they do NOT
# confine the OS user. Operator rails, both binding:
#   - PILOT-FIRST: an operator opts a category in only after running
#     the verifier against a scratch output dir + scratch state DB; a
#     reviewed pilot precedes any production opt-in (post-commit
#     operator step).
#   - BACKEND CHOICE: strong isolation (the EXEC-1C wsl2 sandbox
#     backend, opt-in via GEMMA_EXEC1C_BACKEND) replaces the v1
#     process-level blast radius when the operator opts in; the v1
#     process backend remains the default with the owner-accepted
#     heuristic posture above.
#
# BUDGET/PERFORMANCE HONESTY (B11):
#   - Execution runs on the COORDINATOR thread inside check_freshness —
#     opt-in only. The R-14 threading contract stands unchanged: pool
#     workers never touch the freshness seam, so there is deliberately
#     NO parallelization of execution here.
#   - Hard bound per record: EXEC1B_RECORD_BUDGET_SECONDS (10 s wall
#     clock — the SOLE bound: EXEC-1B-BATCH removed the per-pair
#     timeout, so a hanging pair now fails the record at the cap
#     instead of timing out one pair and continuing). The batched
#     driver also collapsed the spawn count to ONE child per record
#     (the EXEC-1B pilot measured ~75 ms per pair, spawn-dominated:
#     ~50,587 pair executions -> ~63 min wall; one child per record
#     makes a typical record one spawn + milliseconds of in-process
#     execution). The measured io_pairs corpus (371 python records,
#     EXEC-1A census) stays bounded at ~62 min of ADDED scan time in
#     the absolute worst case (371 records x 10 s); typical records
#     execute in milliseconds, so a typical opt-in scan adds
#     milliseconds per record.
#   - --revise re-audits every codemod candidate through the SAME seam
#     (check_freshness), so a revise pass pays the same per-record
#     bound on each candidate it re-audits under this strategy.
# ---------------------------------------------------------------------------

# B3 constants — named, documented, pinned by tests (which monkeypatch
# them small). The per-record budget bounds the WHOLE record and is the
# sole wall-clock bound (EXEC-1B-BATCH removed the per-pair timeout:
# one child per record runs every pair, so the record cap is the pair
# bound too).
EXEC1B_RECORD_BUDGET_SECONDS = 10.0

# B4 pre-gate sets (HEURISTIC, see the block above). Import roots whose
# code may run at all: the standard-library no-side-effect staples a
# Codeforces-style script legitimately needs.
# EXEC-1B-REFINE (F5, 2026-12-12): the pilot (M5,
# qa_qc/reports/EXEC-1B_PILOT_2026-12-12.md) measured 5 legitimate
# programs quarantined for allowlist gaps — 3 importing time, 1
# operator, 1 array, common competitive-programming stdlib staples —
# so exactly these three roots are added. tkinter (the fourth module
# the pilot saw) DELIBERATELY STAYS OUT: a GUI capability is unneeded
# for scored stdin/stdout programs and its import can touch a display
# server. The conservative posture is otherwise unchanged: the RC4/RC5
# arms below stay verbatim and every other rejection class is untouched.
_IO_EXEC_IMPORT_ALLOWLIST = frozenset(
    {
        "math",
        "re",
        "string",
        "collections",
        "itertools",
        "functools",
        "heapq",
        "bisect",
        "decimal",
        "fractions",
        "typing",
        "random",
        "sys",
        "time",
        "operator",
        "array",
    }
)
# ANY syntactic reference to these names is rejected (EXEC-1B iter-3
# RC5): a direct call, a bare Name binding or load (an alias such as
# `h = __import__` used to slip past the call-site-only rule), and an
# attribute named like one (obj.eval / obj.open, called or not) — the
# interpreter-level code-creation and introspection surface. The
# conservative match is name-based, so a benign variable/method that
# merely shares one of these names is rejected too (a quarantine
# reason, never a compromise).
_IO_EXEC_FORBIDDEN_CALLS = frozenset(
    {
        "exec",
        "eval",
        "compile",
        "__import__",
        "open",
        "getattr",
        "setattr",
        "delattr",
        "vars",
        "globals",
        "locals",
        "breakpoint",
    }
)
# EXEC-1B-BATCH (B5, co-residence hardening, owner decision 2026-12-14):
# ANY ast.Attribute whose name is one of these frame/introspection
# attributes is rejected by the pre-gate below, whatever the receiver.
# The batched driver (one child per record, EXEC-1B-BATCH design record
# handoffs/EXEC-1B-BATCH_design.md §5) shares the child process with
# the candidate, so a frame reference is the shortest path from a pair
# back to the driver's state — sys._getframe().f_globals, obj.f_back,
# generator .gi_frame, a sys.settrace hook — and rejecting these names
# closes that walk. This STRENGTHENS the gate (a new rejection arm; no
# existing arm changes). Same heuristic class as the arms above: the
# match is by NAME, so a benign attribute that merely shares one of
# these names is rejected too (a quarantine reason, never a compromise);
# runtime-assembled names remain owner-accepted residual risk (stage C
# is the fix).
_IO_EXEC_FORBIDDEN_ATTRS = frozenset(
    {
        "_getframe",
        "_current_frames",
        "settrace",
        "setprofile",
        "f_globals",
        "f_locals",
        "f_builtins",
        "f_back",
        "gi_frame",
        "cr_frame",
        "ag_frame",
        "tb_frame",
    }
)
# Any bare Name with one of these ids is rejected (a module reference,
# imported or not — an undefined name would fail at runtime anyway, and
# refusing it keeps the gate's decision structural).
_IO_EXEC_FORBIDDEN_MODULES = frozenset(
    {
        "os",
        "subprocess",
        "socket",
        "shutil",
        "pathlib",
        "ctypes",
        "importlib",
        "io",
        "builtins",
        "signal",
        "multiprocessing",
        "threading",
    }
)
# Bounded reason discipline (the module's _REASON_MAX_CHARS idiom,
# applied per fragment and per list): one reason's embedded
# expected/got/stderr fragment and the reasons list length.
_IO_EXEC_TEXT_MAX_CHARS = 120
EXEC1B_MAX_REASONS = 10

# B6 stats keys — the RECORDED key set of executed_test_stats, every
# scan carrying ALL seven with explicit zeros (the duplicate_of_provider
# / EXEC-1A census explicit-zero idiom; consumers read a measured 0,
# never a missing signal).
EXEC1B_STAT_KEYS: Tuple[str, ...] = (
    "records_attempted",
    "records_passed",
    "records_failed",
    "pairs_total",
    "pairs_matched",
    "gate_rejections",
    "timeouts",
)

# B6 per-scan stats sink: harvest_category's row loop installs a fresh
# zeroed dict around each dataset scan when (and only when) the
# category's resolved strategy is io_exec; the strategy callable adds
# its per-record delta while a sink is installed. Coordinator-thread
# mutation only — the R-14 contract already pins that every
# check_freshness call runs on the coordinator (workers never touch the
# seam). When NO sink is installed (direct callers, --revise re-audit,
# every non-io_exec category), stats are simply not collected:
# INFORMATIONAL keeps last-harvest-scan semantics without a second
# execution. Module-global mutation here mirrors the documented seam
# shape (_apply_verifier_strategies: single process, run() the only
# writer, one config at a time — R-16's lockfile owns multi-process
# serialization). An aborting scan can leak an orphaned sink dict; the
# next install replaces the global and no reader ever revisits the
# orphan (the snapshot is taken by the scan that installed it).
_IO_EXEC_STATS_SINK: Optional[Dict[str, int]] = None


def _io_exec_stats_begin() -> None:
    """Install a fresh zeroed stats sink for the duration of one scan."""
    global _IO_EXEC_STATS_SINK
    _IO_EXEC_STATS_SINK = {name: 0 for name in EXEC1B_STAT_KEYS}


def _io_exec_stats_end() -> Optional[Dict[str, int]]:
    """Return a copy of the installed sink and uninstall it (the scan's
    snapshot); None when no sink was installed."""
    global _IO_EXEC_STATS_SINK
    snapshot = dict(_IO_EXEC_STATS_SINK) if _IO_EXEC_STATS_SINK is not None else None
    _IO_EXEC_STATS_SINK = None
    return snapshot


def _io_exec_stats_add(delta: Dict[str, int]) -> None:
    """Accumulate one record's stats delta into the installed sink (a
    no-op when no scan is collecting)."""
    if _IO_EXEC_STATS_SINK is None:
        return
    for name, value in delta.items():
        _IO_EXEC_STATS_SINK[name] += value


def _io_exec_brief(value: Any) -> str:
    """One bounded reason fragment (B5): whitespace collapsed, truncated
    to _IO_EXEC_TEXT_MAX_CHARS with the module's [truncated] tail."""
    flat = " ".join(str(value).split())
    if len(flat) > _IO_EXEC_TEXT_MAX_CHARS:
        flat = flat[:_IO_EXEC_TEXT_MAX_CHARS] + "...[truncated]"
    return flat


def _io_exec_normalize_output(text: str) -> str:
    """
    B5 comparison normalization, applied to BOTH the captured stdout and
    the pair's expected output (documented, symmetric): per-line
    trailing-whitespace strip with blank-line tails joined back —
    "\\n".join(line.rstrip() for line in text.splitlines()). splitlines
    already absorbs \\r\\n/\\r/\\n (a Windows child's CRLF stdout
    compares equal to an expected \\n payload line-for-line).
    """
    return "\n".join(line.rstrip() for line in text.splitlines())


def _io_exec_child_env() -> Dict[str, str]:
    """
    B3 minimal environment for the child process. Windows: SYSTEMROOT
    ONLY (its absence breaks CRT/loader process creation — the one
    variable whose leak risk is outweighed by the child failing to
    start at all); every other platform: an EMPTY env. Rationale: the
    child runs UNTRUSTED code, so the environment is a secret and
    behavior channel — PATH/HOME/USERPROFILE/token material/appdata
    pointers are all withheld. -I already neutralizes PYTHONPATH and
    user site-packages inside the interpreter; env scrubbing removes
    the rest from the child's view entirely (defense in depth, still
    not a boundary — see the security posture block).
    """
    if os.name == "nt":
        system_root = os.environ.get("SYSTEMROOT") or os.environ.get("SystemRoot")
        return {"SYSTEMROOT": system_root} if system_root else {}
    return {}


# ---------------------------------------------------------------------------
# EXEC-1C (stage C, owner decision 2026-12-14 "WSL2 Ubuntu backend", design
# record handoffs/EXEC-1C_design.md): the OPT-IN strong-isolation execution
# backend — one bubblewrap sandbox inside the WSL2 VM per record, on top of
# the unchanged EXEC-1B-BATCH driver protocol. OPT-IN ONLY: the backend is
# an operator/deployment fact carried by environment variables (no config
# key, no verifier spelling, no schema change, no CA lockstep — the CA
# subprocess inherits the environment). FAIL CLOSED: an unavailable or
# misconfigured WSL2/distro/bwrap raises a bounded RuntimeError, NEVER a
# silent fall back to the v1 process backend.
# ---------------------------------------------------------------------------

# Backend selection env var: unset/empty/"process" -> the v1 same-OS process
# backend (byte-identical spawn, still the default); "wsl2" -> this backend;
# anything else -> a bounded RuntimeError (unknown backend, never a fallback).
EXEC1C_BACKEND_ENV = "GEMMA_EXEC1C_BACKEND"
# Distro selection env var: unset/empty -> "Ubuntu" (the surveyed default).
EXEC1C_DISTRO_ENV = "GEMMA_EXEC1C_DISTRO"
# Outer spawn timeout = record budget + grace. The INNER `timeout
# --kill-after=1` fires first (TERM at the budget; KILL one second later),
# so the outer cap is a backstop that normally never triggers.
EXEC1C_WSL_GRACE_SECONDS = 2.0
# prlimit resource bounds inside the sandbox (address space / process count).
EXEC1C_MEMORY_BYTES = 536870912
EXEC1C_MAX_PROCS = 64
# Per-probe wall bound for the preflight (wsl.exe warm call ~200 ms; this
# absorbs a cold VM start without ever hanging a record).
EXEC1C_PREFLIGHT_TIMEOUT_SECONDS = 30.0
# Preflight cache: distro -> sandbox python path (resolved once per distro
# per process; tests clear it when monkeypatching env/probes).
_EXEC1C_PREFLIGHT: Dict[str, str] = {}
# A Windows drive path (C:\a\b or C:/a/b) for _exec1c_wsl_path.
_EXEC1C_DRIVE_PATH_RE = re.compile(r"([A-Za-z]):[\\/](.*)")


def _exec1c_backend() -> str:
    """
    The EXEC-1C backend selector (pure): "process" (the v1 default —
    unset/empty/"process") or "wsl2" (opt-in strong isolation). Any other
    value raises a bounded RuntimeError naming the env var and the value —
    the backend NEVER silently falls back on a typo.
    """
    value = os.environ.get(EXEC1C_BACKEND_ENV, "")
    if value in ("", "process"):
        return "process"
    if value == "wsl2":
        return "wsl2"
    raise RuntimeError(
        f"exec1c: unknown backend {_io_exec_brief(value)!r}"
        f" ({EXEC1C_BACKEND_ENV}; accepted: unset/empty, process, wsl2)"
    )


def _exec1c_distro() -> str:
    """The WSL distro to run the sandbox in (pure): the env value, or the
    surveyed default "Ubuntu" when unset/empty. Empty -> default."""
    value = os.environ.get(EXEC1C_DISTRO_ENV, "")
    return value if value else "Ubuntu"


def _exec1c_preflight(distro: str) -> str:
    """
    FAIL-CLOSED backend availability check (EXEC-1C C1): verifies the
    distro has bubblewrap and resolves the sandbox python path, returning
    that path (cached per distro in _EXEC1C_PREFLIGHT). Any failure —
    missing wsl.exe (OSError), missing distro, missing bwrap, missing or
    empty python3 resolution, probe timeout, non-zero probe rc — raises a
    bounded RuntimeError naming the backend and distro. It NEVER falls
    back to the process backend.
    """
    cached = _EXEC1C_PREFLIGHT.get(distro)
    if cached:
        return cached
    prefix = f"exec1c: wsl2 backend preflight failed for distro {_io_exec_brief(distro)!r}"
    try:
        proc = subprocess.run(
            ["wsl.exe", "-d", distro, "-e", "bwrap", "--version"],
            capture_output=True,
            timeout=EXEC1C_PREFLIGHT_TIMEOUT_SECONDS,
            stdin=subprocess.DEVNULL,
        )
    except (OSError, subprocess.TimeoutExpired) as exc:
        raise RuntimeError(
            f"{prefix} (bwrap --version probe: {type(exc).__name__}: {_io_exec_brief(exc)})"
        ) from exc
    if proc.returncode != 0:
        raise RuntimeError(
            f"{prefix} (bwrap --version probe rc {proc.returncode}:"
            f" {_io_exec_brief(proc.stderr)})"
        )
    try:
        proc = subprocess.run(
            [
                "wsl.exe", "-d", distro, "-e", "sh", "-c",
                'readlink -f "$(command -v python3)"',
            ],
            capture_output=True,
            timeout=EXEC1C_PREFLIGHT_TIMEOUT_SECONDS,
            stdin=subprocess.DEVNULL,
        )
    except (OSError, subprocess.TimeoutExpired) as exc:
        raise RuntimeError(
            f"{prefix} (python3 resolve probe: {type(exc).__name__}: {_io_exec_brief(exc)})"
        ) from exc
    if proc.returncode != 0:
        raise RuntimeError(
            f"{prefix} (python3 resolve probe rc {proc.returncode}:"
            f" {_io_exec_brief(proc.stderr)})"
        )
    python_path = proc.stdout.decode("utf-8", errors="replace").strip()
    if not python_path:
        raise RuntimeError(
            f"{prefix} (python3 resolve probe returned an empty path)"
        )
    _EXEC1C_PREFLIGHT[distro] = python_path
    return python_path


def _exec1c_wsl_path(windows_path: Any) -> str:
    """
    Windows drive path -> the WSL2 mount point (pure): `C:\\a\\b` ->
    `/mnt/c/a/b` (drive letter lowercased, backslashes -> forward
    slashes; forward-slash separators `C:/a/b` accepted too). A non-drive
    path (UNC, relative, POSIX) raises a bounded RuntimeError — the wsl2
    backend only runs per-record work dirs the parent created on a
    Windows drive.
    """
    if not isinstance(windows_path, str):
        raise RuntimeError(
            f"exec1c: work dir is not a Windows drive path ({type(windows_path).__name__})"
        )
    match = _EXEC1C_DRIVE_PATH_RE.fullmatch(windows_path)
    if match is None:
        raise RuntimeError(
            f"exec1c: work dir is not a Windows drive path: {_io_exec_brief(windows_path)}"
        )
    drive, rest = match.group(1).lower(), match.group(2).replace("\\", "/")
    return f"/mnt/{drive}/{rest}"


def _exec1c_bwrap_argv(
    work_dir: str,
    python_path: str,
    distro: str,
    inner: Optional[List[str]] = None,
) -> List[str]:
    """
    The full WSL2 spawn argv (pure, EXEC-1C C2 / design section 4.2):
    wsl.exe -d <distro> launches the inner `timeout --kill-after=1
    <budget>s`, which wraps a bubblewrap sandbox (`--unshare-all`,
    `--die-with-parent`, `--new-session`, `--clearenv` + a minimal PATH,
    read-only system binds only, private /proc /dev /tmp, the per-record
    /work rw, chdir /work), which execs `prlimit --as= --nproc=` around
    the inner command. prlimit and its options come AFTER every bwrap
    option and immediately BEFORE the inner command. `inner` is a test
    seam (the production call passes None and gets the fixed driver
    argv); the work dir is translated to its WSL mount path.
    """
    if _EXEC1C_DRIVE_PATH_RE.fullmatch(work_dir) is not None:
        work_wsl = _exec1c_wsl_path(work_dir)
    else:
        # Already a POSIX path (non-Windows hosts / already-translated).
        work_wsl = work_dir
    budget_arg = f"{EXEC1B_RECORD_BUDGET_SECONDS:g}s"
    return [
        "wsl.exe", "-d", distro, "-e",
        "timeout", "--kill-after=1", budget_arg,
        "bwrap",
        "--unshare-all", "--die-with-parent", "--new-session",
        "--clearenv", "--setenv", "PATH", "/usr/bin:/bin",
        "--ro-bind", "/usr", "/usr",
        "--ro-bind", "/lib", "/lib",
        "--ro-bind", "/lib64", "/lib64",
        "--ro-bind", "/bin", "/bin",
        "--ro-bind", "/etc/alternatives", "/etc/alternatives",
        "--ro-bind", "/etc/ld.so.cache", "/etc/ld.so.cache",
        "--proc", "/proc",
        "--dev", "/dev",
        "--tmpfs", "/tmp",
        "--bind", work_wsl, "/work",
        "--chdir", "/work",
        "prlimit",
        f"--as={EXEC1C_MEMORY_BYTES}",
        f"--nproc={EXEC1C_MAX_PROCS}",
        *(
            inner
            if inner is not None
            else [
                python_path, "-I", "-B",
                "/work/driver.py", "/work/candidate.py", "/work/inputs.json",
            ]
        ),
    ]


def _io_exec_gate_reason(full_code: Any) -> Optional[str]:
    """
    B4 static AST pre-gate, run BEFORE any execution and BEFORE any file
    is written for the record (a gate-rejected payload leaves no file —
    test-pinned). Parses once; returns a bounded "pre-gate: ..." reason
    on any rejection, None when the code passes:

      - Import/ImportFrom whose root is outside _IO_EXEC_IMPORT_ALLOW-
        LIST (relative imports, level > 0, included);
      - a direct Call to any _IO_EXEC_FORBIDDEN_CALLS name (exec/eval/
        compile/__import__/open/getattr/setattr/delattr/vars/globals/
        locals/breakpoint);
      - ANY bare Name whose id is a forbidden callable name, Load or
        Store (EXEC-1B iter-3 RC5(a): the alias route `h = __import__`
        / `e = eval` / `f = open` used to bypass the call-site-only
        rule — a one-line local binding made every forbidden-call rule
        a no-op; now the NAME itself is the rejection, so `open = 1`
        is rejected too);
      - an Attribute-form Call whose method name is a forbidden name
        (EXEC-1B iter-2 RC4(b): obj.eval(...) / obj.open(...) on user
        data no longer slips past the Name-only rule);
      - ANY attribute reference whose name is a forbidden callable
        name, called or not (EXEC-1B iter-3 RC5(b): `e = h.eval` is
        the attribute-side alias of RC5(a) and is rejected before it
        can be stored and invoked);
      - any attribute access whose name is a dunder (starts AND ends
        with "__" — the object-graph escape ladder);
      - any attribute access named "modules" (EXEC-1B iter-2 RC4(a):
        sys.modules[...] subscript reaches loaded modules — nt, os,
        already-imported packages — WITHOUT a Name-reference to a
        forbidden id and without any dunder; deliberately conservative:
        ANY object's .modules is rejected, not just sys.modules);
      - any attribute access whose name is a frame/introspection name
        in _IO_EXEC_FORBIDDEN_ATTRS (EXEC-1B-BATCH B5: _getframe /
        _current_frames / settrace / setprofile / f_globals / f_locals
        / f_builtins / f_back / gi_frame / cr_frame / ag_frame /
        tb_frame) — the co-residence hardening: the candidate shares
        the child with the fixed driver, and a frame reference is the
        shortest path from a pair to driver state, so ANY receiver's
        frame-ish attribute is refused;
      - any bare Name referencing an _IO_EXEC_FORBIDDEN_MODULES id (os,
        subprocess, socket, shutil, pathlib, ctypes, importlib, io,
        builtins, signal, multiprocessing, threading), imported or not.

    FALSE POSITIVES ARE ACCEPTABLE for the v1 opt-in heuristic, and
    RC5 EXPANDS THAT CLASS ON PURPOSE: the match is by NAME, so a
    legitimate user-defined variable, method or attribute that merely
    shares a forbidden builtin name is rejected too — `open = sys.stdin`
    as a local handle, a user method named `eval` on a parser class, a
    non-call attribute reference such as `re.compile` held in a
    variable. A false rejection costs one quarantine reason (the
    record never executes), never a compromise.
    HEURISTIC, NOT A BOUNDARY — the full residual-risk statement, the
    owner acceptance date (2026-12-12) and the pilot-first rail are in
    the EXEC-1B block above check_freshness. The remaining known
    evasion classes — reachable object-graph walks without literal
    dunders (which subsumes names recovered from __builtins__-style
    dict subscripts, since RC5 rejects only the syntactic name and
    attribute forms), runtime string assembly (an attribute or builtin
    name built from pieces at runtime is invisible to a static AST
    walk), hostile data smuggled through the pair stdin, the allowlist's
    own power (sys), and grandchildren outliving the harness child's
    bounded timeout kill — remain OWNER-ACCEPTED residual risk,
    targeted by the EXEC-1C wsl2 strong-isolation backend (opt-in);
    a heuristic gap in the process backend is only an owner-accepted
    residual there. A payload
    that does not parse is also rejected (it could only crash at
    execution; refusing it keeps the verdict static and the budget
    unspent).
    """
    if not isinstance(full_code, str):
        return "pre-gate: full_code is not text"
    try:
        # F2 (EXEC-1B-REFINE): static parse only — invalid-escape payloads
        # must not leak a <unknown>:N SyntaxWarning to the console; the
        # local ignore changes no reason text (parse outcome is identical).
        with warnings.catch_warnings():
            warnings.simplefilter("ignore", SyntaxWarning)
            tree = ast.parse(full_code)
    except _PAYLOAD_PARSE_ERRORS as exc:
        return f"pre-gate: full_code does not parse ({type(exc).__name__})"
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            for alias in node.names:
                if alias.name.partition(".")[0] not in _IO_EXEC_IMPORT_ALLOWLIST:
                    return f"pre-gate: import of {_io_exec_brief(alias.name)} is outside the allowlist"
        elif isinstance(node, ast.ImportFrom):
            root = (node.module or "").partition(".")[0]
            if node.level or root not in _IO_EXEC_IMPORT_ALLOWLIST:
                where = node.module if node.module else "<relative>"
                return f"pre-gate: from-import of {_io_exec_brief(where)} is outside the allowlist"
        elif isinstance(node, ast.Call):
            func = node.func
            if isinstance(func, ast.Name) and func.id in _IO_EXEC_FORBIDDEN_CALLS:
                return f"pre-gate: call to {func.id}() is forbidden"
            if isinstance(func, ast.Attribute) and func.attr in _IO_EXEC_FORBIDDEN_CALLS:
                # RC4(b): attribute-form code-creation/introspection calls
                # (obj.eval / obj.open / ...) on data the gate cannot type.
                return f"pre-gate: attribute-form call to .{func.attr}() is forbidden"
        if isinstance(node, ast.Attribute):
            if node.attr.startswith("__") and node.attr.endswith("__"):
                return f"pre-gate: dunder attribute access {_io_exec_brief(node.attr)}"
            if node.attr == "modules":
                # RC4(a): the sys.modules[...] subscript escape to nt / any
                # loaded module — conservative over ANY receiver's .modules.
                return "pre-gate: attribute access '.modules' is forbidden (module registry reach)"
            if node.attr in _IO_EXEC_FORBIDDEN_CALLS:
                # RC5(b): any attribute REFERENCE to a forbidden callable name
                # (called or not) — the `e = h.eval` alias route. A call-form
                # attribute (h.eval(...)) is caught by the Call arm above
                # first (ast.walk visits the Call node before its func).
                return (
                    f"pre-gate: reference to forbidden callable attribute"
                    f" '.{node.attr}' (alias-safe)"
                )
            if node.attr in _IO_EXEC_FORBIDDEN_ATTRS:
                # EXEC-1B-BATCH (B5): frame/introspection attributes over
                # ANY receiver — the co-residence hardening closing the
                # frame-walk path from a pair to the batched driver's
                # state (design record §5). A pure STRENGTHENING arm: it
                # only adds rejections; every arm above is unchanged.
                return (
                    f"pre-gate: frame/introspection attribute access"
                    f" '.{node.attr}' is forbidden"
                )
        elif isinstance(node, ast.Name):
            if node.id in _IO_EXEC_FORBIDDEN_MODULES:
                return f"pre-gate: forbidden module reference {node.id}"
            if node.id in _IO_EXEC_FORBIDDEN_CALLS:
                # RC5(a): a bare Name (Load OR Store) whose id is a forbidden
                # callable — closes the `h = __import__; h('os')` alias escape
                # from the iter-2 security pass. Conservative by design: even
                # `open = <handle>` as a plain variable name is rejected (a
                # quarantine reason, never a compromise). Direct Call forms
                # keep their dedicated reasons (the Call node is visited
                # before its func in ast.walk order).
                return (
                    f"pre-gate: reference to forbidden callable"
                    f" '{node.id}' (alias-safe)"
                )
    return None


def _io_exec_parse_pairs(unit_tests: Any) -> Optional[List[Tuple[str, str]]]:
    """
    B3 re-parse of the io_pairs payload (the strategy only calls this
    after classify_test_payload proved the shape): every element
    literal_evals to a dict with BOTH input and output keys; values are
    str-coerced (the measured corpus carries strings; a non-str scalar
    still gets an honest textual comparison). None on any deviation —
    defensive totality for direct callers and hostile marshalling.
    """
    if unit_tests is None:
        return None
    if isinstance(unit_tests, str):
        elements: List[Any] = [unit_tests]
    elif isinstance(unit_tests, (list, tuple)):
        elements = list(unit_tests)
    else:
        return None
    if not elements:
        return None
    pairs: List[Tuple[str, str]] = []
    for element in elements:
        try:
            text = element if isinstance(element, str) else str(element)
        except Exception:
            return None
        try:
            # F2 site 4 (LEVER-GUARD-1 FLAG-1): the same local
            # SyntaxWarning suppression as the three REFINE sites —
            # invalid-escape io_pairs elements must not leak console
            # noise from this static re-parse; the returned value is
            # unchanged (literal_eval keeps the backslash either way).
            with warnings.catch_warnings():
                warnings.simplefilter("ignore", SyntaxWarning)
                literal = ast.literal_eval(text)
        except _PAYLOAD_PARSE_ERRORS:
            return None
        if not (
            isinstance(literal, dict) and "input" in literal and "output" in literal
        ):
            return None
        pairs.append((str(literal["input"]), str(literal["output"])))
    return pairs


# EXEC-1B-BATCH (B1/B2, owner decision 2026-12-14): the FIXED child
# driver source — a harness string with NO candidate data, written to
# the per-record temp dir as driver.py and spawned once per record as
# [sys.executable, -I, -B, driver.py, candidate.py, inputs.json]. It
# reads the candidate source + the pair INPUTS (inputs.json carries
# inputs ONLY — expected outputs never cross into the child), runs each
# pair IN-PROCESS with fresh globals + a fresh __builtins__ copy +
# redirected stdio + sys.argv = [candidate_path], catches SystemExit
# (int -> that code, None -> 0, other -> 1) and every other
# BaseException (bounded traceback into the captured stderr, code 1),
# restores stdio/argv in a finally, and emits one JSON protocol line
# {"index", "returncode", "stdout", "stderr"} per completed pair on the
# child's REAL stdout (the per-pair StringIOs are restored first), so
# a record-level timeout still leaves the completed pairs' results in
# the parent-readable partial stdout. After the last pair the driver
# exits 0. This replaces the v1 per-pair child spawn (design record §3;
# the security posture and the hardened pre-gate above are unchanged
# and BINDING on this driver). Full change for review, owner decision
# 2026-12-14, design record handoffs/EXEC-1B-BATCH_design.md §3: this
# constant replaces the v1 per-pair child spawn with the batched
# in-process driver. The candidate source it exec()s is ALWAYS the
# pre-gated full_code (the gate above rejected forbidden imports,
# calls, modules, dunders, .modules and frame attributes before this
# child was spawned), the expected outputs NEVER enter this child, and
# each pair runs in fresh globals + a fresh __builtins__ copy +
# redirected stdio so nothing crosses pair boundaries.
_IO_EXEC_DRIVER_SOURCE = r'''import builtins
import json
import sys
import traceback
from io import StringIO


def _driver_main(argv):
    candidate_path = argv[1]
    inputs_path = argv[2]
    with open(candidate_path, "r", encoding="utf-8") as handle:
        source = handle.read()
    with open(inputs_path, "r", encoding="utf-8") as handle:
        inputs = json.load(handle)
    if not isinstance(inputs, list):
        inputs = []
    real_stdout = sys.stdout
    saved_stdin = sys.stdin
    saved_stdout = sys.stdout
    saved_stderr = sys.stderr
    saved_argv = list(sys.argv)
    for index, pair_input in enumerate(inputs):
        text = pair_input if isinstance(pair_input, str) else str(pair_input)
        if not text.endswith("\n"):
            text = text + "\n"
        out = StringIO()
        err = StringIO()
        code = 0
        sys.stdin = StringIO(text)
        sys.stdout = out
        sys.stderr = err
        sys.argv = [candidate_path]
        g = {
            "__name__": "__main__",
            "__file__": candidate_path,
            "__builtins__": dict(builtins.__dict__),
        }
        try:
            exec(compile(source, candidate_path, "exec"), g)
        except SystemExit as exc:
            detail = exc.code
            if detail is None:
                code = 0
            elif isinstance(detail, int):
                code = int(detail)
            else:
                code = 1
                err.write(str(detail)[:2000])
        except BaseException:
            code = 1
            err.write(traceback.format_exc()[-2000:])
        finally:
            sys.stdin = saved_stdin
            sys.stdout = saved_stdout
            sys.stderr = saved_stderr
            sys.argv = saved_argv
        real_stdout.write(
            json.dumps(
                {
                    "index": index,
                    "returncode": code,
                    "stdout": out.getvalue(),
                    "stderr": err.getvalue(),
                }
            )
            + "\n"
        )
        real_stdout.flush()
        g = None
    return 0


if __name__ == "__main__":
    sys.exit(_driver_main(sys.argv))
'''


def _io_exec_run_record(
    record: Dict[str, Any],
) -> Tuple[bool, List[str], Dict[str, int]]:
    """
    The B3/B4/B5 harness for one io_pairs record (EXEC-1B-BATCH, owner
    decision 2026-12-14: ONE batched child per record): pre-gate ->
    pairs re-parse -> zero-budget pre-spawn guard -> fresh isolated
    temp dir (candidate.py + the FIXED driver source + inputs.json
    carrying the pair INPUTS ONLY — expected outputs stay here in the
    parent) -> ONE bounded subprocess -> JSONL protocol parse ->
    normalized comparison, in pair order. Returns (is_fresh, bounded
    reasons, this record's stats delta). The temp dir is removed in a
    finally on every path. EXEC1B_RECORD_BUDGET_SECONDS wall clock is
    the SOLE bound (the per-pair timeout is gone): a non-positive
    budget fails the record with zero writes and zero spawns; a record
    that hangs is killed/reaped by subprocess.run at the cap with its
    PARTIAL stdout kept, so completed pairs still evaluate. Either way
    -> (False, [<reason naming pairs completed/total>]).
    """
    stats: Dict[str, int] = {
        "records_attempted": 1,
        "records_passed": 0,
        "records_failed": 0,
        "pairs_total": 0,
        "pairs_matched": 0,
        "gate_rejections": 0,
        "timeouts": 0,
    }
    full_code = record.get("full_code")
    gate = _io_exec_gate_reason(full_code)
    if gate is not None:
        stats["records_failed"] = 1
        stats["gate_rejections"] = 1
        return False, [gate], stats
    pairs = _io_exec_parse_pairs(record.get("unit_tests"))
    if not pairs:
        # Defensive only: the strategy reaches here exactly for io_pairs
        # payloads, so a re-parse failure means the caller bypassed the
        # classifier contract. No execution, bounded honest reason.
        stats["records_failed"] = 1
        return False, ["pre-execution: io_pairs payload re-parse failed"], stats
    stats["pairs_total"] = len(pairs)
    if EXEC1B_RECORD_BUDGET_SECONDS <= 0:
        # B3 zero-budget pre-spawn guard: a non-positive budget fails the
        # record BEFORE any temp dir, file write or spawn (test-pinned:
        # zero writes, zero spawns, reason naming 0/N + budget).
        stats["records_failed"] = 1
        return False, [
            f"io-exec: record budget ({EXEC1B_RECORD_BUDGET_SECONDS}s)"
            f" exhausted after 0/{len(pairs)} pairs"
        ], stats

    reasons: List[str] = []
    matched = 0
    all_ok = True
    timed_out = False
    child_rc = 0
    protocol_text = ""
    work_dir = tempfile.mkdtemp(prefix="gemma-exec1b-")
    try:
        candidate_path = os.path.join(work_dir, "candidate.py")
        driver_path = os.path.join(work_dir, "driver.py")
        inputs_path = os.path.join(work_dir, "inputs.json")
        with open(candidate_path, "w", encoding="utf-8", newline="\n") as handle:
            handle.write(full_code)
        with open(driver_path, "w", encoding="utf-8", newline="\n") as handle:
            handle.write(_IO_EXEC_DRIVER_SOURCE)
        # B1: inputs.json carries the pair INPUTS ONLY — the expected
        # outputs stay in the parent and never cross into the child.
        with open(inputs_path, "w", encoding="utf-8", newline="\n") as handle:
            json.dump([pair_input for pair_input, _ in pairs], handle)
        # EXEC-1C backend dispatch (opt-in, design section 4.3): the
        # DEFAULT process backend stays BYTE-IDENTICAL to EXEC-1B-BATCH
        # (same argv, same scrubbed env, same record-budget timeout);
        # the opt-in wsl2 backend swaps in the bubblewrap argv, an
        # inherited launcher env (bwrap clears the sandbox env itself)
        # and the budget+grace outer backstop. Everything else — files,
        # cwd, stdin, capture — is shared.
        backend = _exec1c_backend()
        if backend == "wsl2":
            distro = _exec1c_distro()
            python_path = _exec1c_preflight(distro)
            child_argv = _exec1c_bwrap_argv(work_dir, python_path, distro)
            child_env = None
            child_timeout = EXEC1B_RECORD_BUDGET_SECONDS + EXEC1C_WSL_GRACE_SECONDS
        else:
            child_argv = [
                sys.executable, "-I", "-B", driver_path, candidate_path, inputs_path
            ]
            child_env = _io_exec_child_env()
            child_timeout = EXEC1B_RECORD_BUDGET_SECONDS
        try:
            proc = subprocess.run(
                child_argv,
                capture_output=True,
                timeout=child_timeout,
                cwd=work_dir,
                env=child_env,
                stdin=subprocess.DEVNULL,
            )
        except subprocess.TimeoutExpired as exc:
            # subprocess.run kills and reaps the child on timeout — no
            # orphan process survives this branch (test-pinned). The
            # PARTIAL stdout is KEPT: every completed pair's protocol
            # line still evaluates below (B3).
            timed_out = True
            stats["timeouts"] += 1
            partial = exc.stdout
            protocol_text = (
                partial.decode("utf-8", errors="replace")
                if isinstance(partial, (bytes, bytearray))
                else ""
            )
        except OSError as exc:
            all_ok = False
            reasons.append(
                f"io-exec: child could not start"
                f" ({type(exc).__name__}: {_io_exec_brief(exc)})"
            )
        else:
            child_rc = proc.returncode
            if backend == "wsl2" and child_rc in (124, 137):
                # EXEC-1C timeout mapping (WSL2 only): the inner `timeout
                # --kill-after=1` fired (124 = TERM, 137 = KILL after
                # grace) BEFORE the outer backstop — treat it exactly
                # like TimeoutExpired: the PARTIAL protocol text is kept,
                # every completed pair still evaluates below, and the
                # first missing pair becomes the failure point.
                timed_out = True
                stats["timeouts"] += 1
                protocol_text = proc.stdout.decode("utf-8", errors="replace")
            else:
                protocol_text = proc.stdout.decode("utf-8", errors="replace")
    finally:
        shutil.rmtree(work_dir, ignore_errors=True)

    if all_ok:
        # B4 protocol parse: one JSON object per completed pair on the
        # child's real stdout. Malformed lines, non-dict values,
        # non-integer or out-of-range indices and shape-missing results
        # are ignored (the pair then counts as missing below).
        results: Dict[int, Dict[str, Any]] = {}
        for line in protocol_text.splitlines():
            line = line.strip()
            if not line:
                continue
            try:
                obj = json.loads(line)
            except ValueError:
                continue
            if not isinstance(obj, dict):
                continue
            index = obj.get("index")
            if isinstance(index, bool) or not isinstance(index, int):
                continue
            if not 0 <= index < len(pairs):
                continue
            if not ("returncode" in obj and "stdout" in obj and "stderr" in obj):
                continue
            results[index] = obj
        for index, (pair_input, pair_output) in enumerate(pairs):
            result = results.get(index)
            if result is None:
                # The FIRST pair without a result is the failure point:
                # a batch timeout (the cap killed the child mid-pair)
                # or a child exit before that pair ran. Pairs after it
                # never ran; the record fails either way (verdict
                # parity with v1: a hanging pair failed the record
                # there too).
                all_ok = False
                if timed_out:
                    reasons.append(
                        f"io-exec: record budget"
                        f" ({EXEC1B_RECORD_BUDGET_SECONDS}s) timed out"
                        f" after {index}/{len(pairs)} pairs"
                        f" (pair {index} has no result)"
                    )
                else:
                    reasons.append(
                        f"io-exec: child exited {child_rc} after"
                        f" {index}/{len(pairs)} pairs"
                        f" (pair {index} has no result)"
                    )
                break
            got_norm = _io_exec_normalize_output(result["stdout"])
            expected_norm = _io_exec_normalize_output(pair_output)
            if result["returncode"] != 0:
                all_ok = False
                reasons.append(
                    f"io-exec: pair {index} exited {result['returncode']}"
                    f" (stderr: {_io_exec_brief(result['stderr'])}"
                    f" | expected: {_io_exec_brief(expected_norm)}"
                    f" | got: {_io_exec_brief(got_norm)})"
                )
            elif got_norm != expected_norm:
                all_ok = False
                reasons.append(
                    f"io-exec: pair {index} output mismatch"
                    f" (expected: {_io_exec_brief(expected_norm)}"
                    f" | got: {_io_exec_brief(got_norm)})"
                )
            else:
                matched += 1

    stats["pairs_matched"] = matched
    if all_ok and not reasons:
        stats["records_passed"] = 1
        return True, [], stats
    stats["records_failed"] = 1
    if len(reasons) > EXEC1B_MAX_REASONS:
        reasons = reasons[:EXEC1B_MAX_REASONS] + [
            f"io-exec: (+{len(reasons) - EXEC1B_MAX_REASONS} more bounded reasons suppressed)"
        ]
    return False, reasons, stats


def _freshness_io_exec(record: Dict[str, Any]) -> Tuple[bool, List[str]]:
    """
    EXEC-1B strategy callable (registry key "io_exec"; operator spelling
    python_io_exec). Verdict semantics (B5): ALL pairs match ->
    (True, []); any mismatch, non-zero exit, crash, timeout, budget
    exhaustion, or pre-gate rejection -> (False, [bounded reasons]) —
    routed to quarantine by the UNCHANGED row-loop seam.

    B2 passthrough, documented: payloads the classifier reports as
    absent/spec/executable_code/other return (True, []) with ZERO
    execution attempt — this verifier judges only what it can execute
    (stdin/stdout pair programs), and spec/executable payloads are not
    that. The EXEC-1A census plus the Corpus Architect's
    min_test_pass_rate rule (c) keep the criterion honest for what
    cannot run here.

    SECURITY: the static pre-gate is a HEURISTIC, not a boundary. The
    DEFAULT process backend keeps the blast-radius-limitation-only
    posture (owner-accepted 2026-12-12, pilot-
    first rail). Strong isolation SHIPPED as the OPT-IN EXEC-1C wsl2
    backend (GEMMA_EXEC1C_BACKEND=wsl2; fail-closed preflight, never
    a fallback). Full statement in
    the EXEC-1B block right above the strategy seam tables.
    """
    if classify_test_payload(record.get("unit_tests")) != "io_pairs":
        return True, []
    ok, reasons, stats = _io_exec_run_record(record)
    _io_exec_stats_add(stats)
    return ok, reasons


# R-7 seam + R-11 wiring: FRESHNESS_STRATEGIES is the DEFAULT table
# (category -> strategy NAME); FRESHNESS_STRATEGY_REGISTRY maps names
# to checkers. run() wires the per-category `verifier` config key into
# this table via _apply_verifier_strategies below (R-11, M-2: the key
# was dead pre-R-11 — zero config reads); the import-time contents are
# the defaults for categories whose config carries no verifier, and a
# verifier-less run leaves the table exactly at those contents.
#
# R-11 ruling on the carried R-7 audit suggestion — the per-call
# `set(DEPRECATED_SYMBOLS)` defensive copy: EXPLICITLY REJECTED.
# DEPRECATED_SYMBOLS is a frozenset passed BY IDENTITY to the external
# auditor (pinned by r7 test_auditor_path_receives_the_identical_
# constant). A frozenset cannot be mutated in place, so an auditor
# that tries fails LOUDLY at the call site — the ratified R-7 posture
# (an external contract violation must surface, not be papered over)
# — whereas a per-call mutable copy would let a misbehaving auditor
# mutate its private copy silently and let the two paths' notion of
# "deprecated" drift apart. The content-equality pin stays either way.
FRESHNESS_STRATEGIES: Dict[str, str] = {
    "python": "python_ast",
    "power_systems": "python_ast",
    "java": "java_external",
}
FRESHNESS_STRATEGY_REGISTRY: Dict[str, Callable[[Dict[str, Any]], Tuple[bool, List[str]]]] = {
    "python_ast": _freshness_python_ast,
    # EXEC-1B (stage B, opt-in): the bounded I/O-harness executor. The
    # DEFAULTS table above deliberately gains NO entry for it — a
    # category reaches io_exec only through the python_io_exec config
    # spelling.
    "io_exec": _freshness_io_exec,
    "java_external": _freshness_java_external,
    "passthrough": _freshness_passthrough,
}

# R-11: import-time snapshot of the default table. _apply_verifier_
# strategies RESETS the live table to this snapshot on every run
# BEFORE applying the config's verifier overrides — the iter-2/F2
# design choice: the iter-1 per-entry pop/restore visited only the
# CURRENT config's categories, so a category REMOVED from the config
# kept the previous run's entry and the "verifier-less run leaves the
# table at its import-time contents" guarantee did not hold; the
# wholesale reset makes it hold for the WHOLE table.
_FRESHNESS_STRATEGY_DEFAULTS: Dict[str, str] = dict(FRESHNESS_STRATEGIES)

# R-11 (M-2): accepted `verifier` config spellings -> strategy names.
# These are the OPERATOR spellings; the registry keys above are
# internal names and are deliberately NOT accepted in config — one
# spelling per concept, so an internal name in config fails loudly
# with the accepted list instead of silently aliasing.
#   python_ast_exec -> python_ast: the R-7 python-family strategy
#     (external auditor hook when installed; the built-in AST
#     detector, the pinned path, otherwise).
#   java_static     -> java_external: the java strategy (external
#     auditor; no built-in fallback — the documented R-7 gap).
#   sympy_symbolic / factual_qa -> passthrough: check_freshness
#     returns (True, []) — the record is unconditionally FRESH with
#     no reasons, so nothing ever routes to quarantine. These
#     spellings declare verifier MODALITIES this pipeline does not
#     implement (no symbolic-math or factual-consistency checker
#     exists here); passthrough is the explicit, documented no-op —
#     in contrast to the pre-R-11 state where the whole key silently
#     did nothing for every value.
#   python_io_exec -> io_exec: the EXEC-1B bounded I/O-harness executor
#     (stage B, owner-accepted v1 posture 2026-12-12): io_pairs payloads
#     execute against full_code in a scrubbed per-record subprocess
#     behind the static AST pre-gate; mismatches quarantine, non-io
#     payloads pass through. OPT-IN ONLY — no default category maps to
#     it, and the pilot-first rail precedes production use.
VERIFIER_STRATEGIES: Dict[str, str] = {
    "python_ast_exec": "python_ast",
    "python_io_exec": "io_exec",
    "java_static": "java_external",
    "sympy_symbolic": "passthrough",
    "factual_qa": "passthrough",
}


def _apply_verifier_strategies(categories: Dict[str, Any]) -> None:
    """
    R-11 wiring (M-2): per-category `verifier` config values select
    the freshness strategy through the R-7 seam. Called by run() once
    per run, over EVERY config category, BEFORE either mode's loop —
    harvest and --revise both re-audit through check_freshness.

    validate_config has already guaranteed the input shape: every
    category entry is a mapping and every present `verifier` value is
    a VERIFIER_STRATEGIES spelling.

    The table is first RESET to the import-time snapshot
    (_FRESHNESS_STRATEGY_DEFAULTS), then each config category is
    (re)wired:
    - verifier PRESENT -> FRESHNESS_STRATEGIES[cat] = the mapped
      strategy name.
    - verifier ABSENT   -> no write is needed: the reset has already
      left the category at its import-time default, or with no entry
      at all (check_freshness's .get(cat, "passthrough") is the
      documented default for unmapped categories).

    The reset covers the WHOLE table, not only the current config's
    categories (iter-2, F2: the iter-1 per-entry pop/restore visited
    only current categories, so a category REMOVED from the config
    kept the previous run's entry and the "verifier-less run leaves
    the table exactly at its import-time contents" guarantee was
    false). After a verifier-less run the table is byte-equal to the
    import-time snapshot — same keys, values and order — so a stale
    override from a PREVIOUS run's config can never survive into
    this one and the table never grows entries the defaults did not
    have.

    Mutating module state here is the documented seam shape
    ("FRESHNESS_STRATEGIES[category] = <strategy>", the R-7 note that
    sketched exactly this wiring). Single-process safe: run() is the
    only writer and one process runs one config at a time (R-16's
    lockfile owns multi-process serialization).
    """
    # Reset BEFORE the config's overrides (iter-2, F2): the invariant
    # is about the whole table, so categories absent from this config
    # cannot keep entries a previous run's config wrote.
    FRESHNESS_STRATEGIES.clear()
    FRESHNESS_STRATEGIES.update(_FRESHNESS_STRATEGY_DEFAULTS)
    for cat, cat_cfg in categories.items():
        if "verifier" in cat_cfg:
            FRESHNESS_STRATEGIES[cat] = VERIFIER_STRATEGIES[cat_cfg["verifier"]]


def check_freshness(record: Dict[str, Any], category: str) -> Tuple[bool, List[str]]:
    """
    Freshness gate for one normalized record, consumed in the harvest row
    loop BEFORE any staging write. Signature (record, category) ->
    (is_fresh, reasons) is unchanged from the baseline. Dispatches through
    the R-7 strategy seam: run()-time R-11 verifier wiring overrides the
    default table per category; unknown categories pass through fresh.
    """
    strategy = FRESHNESS_STRATEGIES.get(category, "passthrough")
    checker = FRESHNESS_STRATEGY_REGISTRY[strategy]
    return checker(record)


def _content_sha256(full_code: str) -> str:
    """Content identity for the R-4 split-ownership index: sha256(full_code)."""
    return hashlib.sha256(full_code.encode("utf-8")).hexdigest()


def is_eval_holdout(record: Dict[str, Any], ratio: float) -> bool:
    """
    Deterministic hash split so train/eval never leak across re-runs.

    R-4 (C-4): the bucket is derived from sha256(full_code) ONLY — identical
    code always lands in the same split regardless of header, source dataset,
    or category. Global split ownership across re-runs and eval_holdout_ratio
    changes is enforced by the content_index in HarvesterStateDB.
    """
    digest = _content_sha256(record["full_code"])
    bucket = int(digest[:8], 16) / 0xFFFFFFFF
    return bucket < ratio


# ---------------------------------------------------------------------------
# R-2 (C-2): versioned outputs.
#
# Layout under <output_dir>/<category>/:
#   staging/<staging_stem>@<dataset_sha>.jsonl
#       saved records — the source of truth; one file per (dataset, upstream
#       sha) harvest, written atomically (temp + os.replace + fsync). The
#       stem is INJECTIVE per dataset id (readable sanitized prefix + a
#       10-hex digest of the raw id, via _staging_stem) — QAQC F-1: the
#       sanitized prefix alone is not injective ("org_a/model" vs
#       "org/a_model"), which let one dataset's purge delete a different
#       dataset's current staging.
#   staging/quarantine/<staging_stem>@<sha>.jsonl
#       quarantined records (parallel versioning: re-harvests never duplicate
#       quarantine lines)
#   train.jsonl / eval.jsonl / quarantine.jsonl
#       materialized views of the staging set, rewritten atomically by
#       _compact_category
#   revised.jsonl
#       R-6 derived view: the corpus-staged records carrying a
#       revision_log (revised and reintegrated by a --revise pass),
#       rewritten atomically by every compaction — a version-bump purge
#       that removes revised content from the corpus removes it from
#       this view too, so it never goes stale.
#
# Every record gains `sha` (the dataset revision it was harvested from; the
# documented sentinel "unknown" is used ONLY when the Hub genuinely provides
# no sha) and `harvested_at` (UTC ISO timestamp of the staging write).
# Re-harvesting a dataset at a new sha purges its superseded staging (corpus
# and quarantine), so compacted output contains zero stale-version rows — the
# "revise to the latest version" guarantee the append-era layout broke.
#
# ROTATION & BOUNDED GROWTH (R-16, task-row "quarantine rotation"):
# every output class rotates with versions instead of growing forever.
# Corpus and quarantine staging files are per-(dataset, sha); a
# re-harvest at a new sha purges the superseded file of BOTH classes
# (_purge_superseded_staging), a --revise pass UNLINKS a quarantine
# slot it fully drains (an empty queue slot is no file at all), and
# line-level tears are extracted to bounded .corrupt sidecars. What
# can still grow: (a) the .corrupt sidecars themselves — bounded by
# the number of DISTINCT torn lines ever observed (ordered-dedup
# merge; an operator can inspect and delete them, they are never
# re-read as data), and (b) content_index / content_category /
# canonical_owner rows — one per distinct content sha (or canonical
# key) ever claimed, the deliberate price of global split stability
# (never rebuilt, never purged). Compaction
# cost note (carried R-2/R-14): materializing the split files re-reads
# and re-writes the whole category staging set, O(corpus) x 2 per
# category per run — the fixed price of "staging is the source of
# truth"; a --revise pass adds one more corpus scan (the R-16
# present-in-corpus recount) on categories with quarantine work.
# ---------------------------------------------------------------------------

# Documented sentinel for a genuinely absent upstream sha (never empty).
_SHA_SENTINEL = "unknown"
_STAGING_UNSAFE_CHARS = re.compile(r"[^A-Za-z0-9._-]+")


def _dataset_sha_key(sha: Optional[str]) -> str:
    """Staging/record key for a dataset revision; sentinel when absent."""
    return sha if sha else _SHA_SENTINEL


def _sanitize_dataset_id(dataset_id: str) -> str:
    """
    Readable staging-filename PREFIX for a dataset id.

    Collapses every run of characters outside [A-Za-z0-9._-] (path
    separators, Windows-hostile chars like \\:*?"<>|, whitespace, and '@'
    — reserved as the stem/sha separator) to a single '_'; Windows-unsafe
    leading/trailing dots/underscores are stripped.

    NOT injective by itself: distinct ids CAN collide on this prefix (e.g.
    "org_a/model" vs "org/a_model" both sanitize to "org_a_model"). Staging
    identity is therefore never built from this prefix alone — every
    staging-filename construction site goes through _staging_stem, whose
    sha256(dataset_id) suffix makes the stem injective.
    """
    sanitized = _STAGING_UNSAFE_CHARS.sub("_", dataset_id).strip("._")
    return sanitized or "_"


def _staging_stem(dataset_id: str) -> str:
    """
    Injective staging stem for a dataset id (R-2 iteration 2, QAQC F-1):
    readable sanitized prefix + '__' + the first 10 hex digits of
    sha256(dataset_id). Distinct dataset ids never share a stem, so
    per-(dataset, sha) staging files are truly per-dataset and one
    dataset's superseded-staging purge can never touch another dataset's
    files. All stem construction MUST go through this helper (corpus path,
    quarantine path, purge glob prefix, reconcile's authorized-file probe).
    """
    digest = hashlib.sha256(dataset_id.encode("utf-8")).hexdigest()[:10]
    return f"{_sanitize_dataset_id(dataset_id)}__{digest}"


def _corpus_staging_path(out_dir: Path, dataset_id: str, sha: Optional[str]) -> Path:
    return out_dir / "staging" / f"{_staging_stem(dataset_id)}@{_dataset_sha_key(sha)}.jsonl"


def _quarantine_staging_path(out_dir: Path, dataset_id: str, sha: Optional[str]) -> Path:
    return out_dir / "staging" / "quarantine" / f"{_staging_stem(dataset_id)}@{_dataset_sha_key(sha)}.jsonl"


def _corpus_staging_files(out_dir: Path) -> List[Path]:
    staging = out_dir / "staging"
    return sorted(staging.glob("*.jsonl")) if staging.exists() else []


def _quarantine_staging_files(out_dir: Path) -> List[Path]:
    staging = out_dir / "staging" / "quarantine"
    return sorted(staging.glob("*.jsonl")) if staging.exists() else []


def _staging_sha_key_from_name(name: str) -> Optional[str]:
    """The sha component of a staging filename like <stem>@<sha>.jsonl."""
    if "@" not in name:
        return None
    stem = name.rsplit("@", 1)[1]
    return stem[: -len(".jsonl")] if stem.endswith(".jsonl") else stem


# P0-1: the provenance sidecar's self-describing schema tag.
# Iter-2 audit (F2): v2 adds the content binding — `staging_sha256`, the
# hash of the corpus staging file the sidecar describes — so a partial
# staging/sidecar update can never qualify old bytes under new evidence
# (the export gate re-verifies the binding against the physical file).
PROVENANCE_SCHEMA_VERSION = "provenance.v2"
# P0-1: how a staged record locates its source row. Rows are consumed
# from a fresh streaming pull in order; the (staging file, line index)
# pair IS the stable locator (staging is append-only per file and
# deduplicated at materialization, so line order is the record's
# provenance coordinate).
_SOURCE_ROW_LOCATOR = "staging_line_index"


def _provenance_path(out_dir: Path, dataset_id: str, sha: Optional[str]) -> Path:
    """
    P0-1: the per-(dataset, revision) provenance sidecar path — sits
    beside the staging file it describes, in the same injective-stem
    naming scheme, so the superseded-staging purge and the reconciler's
    ownership model apply to it uniformly.
    """
    return out_dir / "staging" / f"{_staging_stem(dataset_id)}@{_dataset_sha_key(sha)}.provenance.json"


def _write_staging_provenance(
    out_dir: Path,
    dataset_id: str,
    sha: Optional[str],
    *,
    split: str,
    config: Optional[str],
    rows_scanned: int,
    records_staged: int,
    quarantined_staged: int,
    truncated: bool,
    probe_error: Optional[str],
    revision_pinned_preview: bool = False,
    revision_pinned_bulk: bool = False,
    provider: Optional[str] = None,
    source_version: Any = None,
    source_file: Optional[str] = None,
    source_checksum: Optional[str] = None,
    source_url: Optional[str] = None,
    declared_license: Optional[str] = None,
) -> None:
    """
    P0-1 (remediation report, "Store the resolved SHA, config, split,
    source row locator and transformation version in a ... stable
    provenance sidecar"): writes the sidecar documenting exactly what
    this dataset's row loop consumed. Atomic (_atomic_write_json, the
    manifest discipline); failure propagates — a provenance write that
    cannot land must not let the DB commit a revision the evidence
    doesn't describe. Callers: the harvest row loop AFTER the staging
    writes (the same stage-then-commit ordering).

    Audit P0P1-2026-12-02_iter1 (F2): the sidecar also carries TRUTHFUL
    pin evidence — `revision_pinned_preview` / `revision_pinned_bulk`
    are True only when the respective open actually passed the resolved
    revision to the loader. Defaults are False (fail closed): evidence
    absent means unpinned, and the export gate blocks an unpinned
    acquisition from export while retaining the acquisition result.

    Audit P0P1-2026-12-02_iter2 (F2): the sidecar also carries the
    CONTENT BINDING of the corpus staging it describes —
    `staging_sha256` (the streamed sha256 of the staging file at write
    time; None when no corpus staging exists). The export gate
    re-verifies this binding against the physical file, so a partial
    update (staging rewritten, sidecar not) is a blocked mismatched
    pair, never old bytes under new evidence.

    KAGGLE-2: for NON-HF providers the sidecar additionally carries the
    additive acquisition fields — `provider`, `source_version`,
    `source_file`, `source_checksum` (sha256 of the downloaded pinned
    file), `source_url`, and `declared_license` (the declared license OR
    its absence). HF acquisitions pass no provider and keep the exact
    pre-KAGGLE-2 payload (byte-identical sidecars, no new keys);
    PROVENANCE_SCHEMA_VERSION is deliberately NOT bumped — the export
    gate compares `schema` equality and reads only its known fields, so
    the additive keys are inert to it.
    """
    payload: Dict[str, Any] = {
        "schema": PROVENANCE_SCHEMA_VERSION,
        "dataset_id": dataset_id,
        "revision": _dataset_sha_key(sha),
        "split": split,
        "split_role": _source_split_role(split),
        "config": config,
        "source_row_locator": _SOURCE_ROW_LOCATOR,
        "rows_scanned": rows_scanned,
        "records_staged": records_staged,
        "quarantined_staged": quarantined_staged,
        "scan_truncated": bool(truncated),
        "transform_version": HARVESTER_VERSION,
        "revision_pinned_preview": bool(revision_pinned_preview),
        "revision_pinned_bulk": bool(revision_pinned_bulk),
        "written_at": datetime.now(timezone.utc).isoformat(),
    }
    if probe_error is not None:
        payload["probe_error"] = probe_error
    # Iter-2 audit (F2): bind the sidecar to the staging BYTES it
    # describes. The call site guarantees the corpus staging file was
    # just (re)written when records were staged; when none exists the
    # binding is None (and records_staged is 0), which the gate
    # re-verifies against the physical file.
    corpus_staging = _corpus_staging_path(out_dir, dataset_id, sha)
    payload["staging_sha256"] = (
        _file_sha256(corpus_staging) if corpus_staging.exists() else None
    )
    # KAGGLE-2: ADDITIVE provider provenance, NON-HF ONLY. The HF call
    # path passes no provider (the default None), so an HF sidecar's
    # payload is byte-identical to pre-KAGGLE-2 — no new keys, old
    # sidecars and the export gate behave identically (the gate compares
    # `schema` equality and reads only its known fields, so the extra
    # keys on non-HF sidecars are inert to it). source_version is the
    # pinned version exactly as configured; declared_license records the
    # DECLARED license OR ITS ABSENCE (None) — the honest evidence pair.
    if provider is not None and provider != HF_PROVIDER:
        payload["provider"] = provider
        if source_version is not None:
            payload["source_version"] = source_version
        if source_file is not None:
            payload["source_file"] = source_file
        if source_checksum is not None:
            payload["source_checksum"] = source_checksum
        if source_url is not None:
            payload["source_url"] = source_url
        payload["declared_license"] = declared_license
    _atomic_write_json(_provenance_path(out_dir, dataset_id, sha), payload)


def _read_provenance_file(path: Path) -> Optional[Dict[str, Any]]:
    """Tolerant sidecar read from an explicit path: None when absent or
    damaged (the gate flags, it doesn't crash)."""
    try:
        raw = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None
    return raw if isinstance(raw, dict) else None


def _read_staging_provenance(
    out_dir: Path, dataset_id: str, sha: Optional[str]
) -> Optional[Dict[str, Any]]:
    """P0-1: the sidecar for (dataset, revision), or None when absent
    (legacy provenance — pre-P0 staging). Tolerant of JSON damage:
    returns None rather than raising (the gate flags, it doesn't
    crash)."""
    return _read_provenance_file(_provenance_path(out_dir, dataset_id, sha))


def _refresh_staging_provenance_binding(
    out_dir: Path,
    dataset_id: str,
    sha: Optional[str],
    prior_staging: Optional[tuple] = None,
) -> bool:
    """
    Iter-2 audit (F2): keep the sidecar's content binding truthful when
    corpus staging is MERGED rather than rewritten — the --revise
    quarantine drain appends reintegrated rows to the existing staging
    file, so its bytes (and its record count) change without a new
    harvest attempt. Read-modify-write of the binding fields only
    (staging_sha256 / records_staged track the merged file); every other
    field — pin evidence, stream shape, transformation version — is the
    original acquisition's and stays untouched. Best effort on absence:
    a missing or non-current sidecar is left alone (the gate blocks it
    on its own terms — LEGACY_PROVENANCE / PROVENANCE_INVALID).

    Iter-3 audit (F2b): `prior_staging` is the (record count, sha256)
    snapshot the CALLER captured and validated BEFORE the merge. When
    given, the refresh REFUSES (returns False, leaves the mismatch in
    place for the export gate) unless the sidecar's recorded binding
    describes exactly that snapshot — so a revision pass can never
    certify a stale or interrupted staging update as freshly bound.
    """
    path = _provenance_path(out_dir, dataset_id, sha)
    try:
        raw = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return False
    if not isinstance(raw, dict) or raw.get("schema") != PROVENANCE_SCHEMA_VERSION:
        return False
    if prior_staging is not None:
        recorded_count = raw.get("records_staged")
        retained = (
            isinstance(recorded_count, int)
            and not isinstance(recorded_count, bool)
            and recorded_count > 0
        )
        if retained:
            recorded = (recorded_count, raw.get("staging_sha256"))
            expected = (prior_staging[0], prior_staging[1])
            if recorded != expected:
                LOG.warning(
                    f"REFUSE re-bind {dataset_id}@{_dataset_sha_key(sha)}: the"
                    f" recorded binding {recorded} does not describe the validated"
                    f" pre-merge staging {expected} — leaving the mismatch for the"
                    " export gate."
                )
                return False
        # A zero-yield sidecar certifies no retained bytes, so re-binding it
        # to a merge that passed the inheritance gate is safe: the pin flags
        # it keeps are the acquisition's own and the gate still refuses an
        # unpinned contribution.
    staging_path = _corpus_staging_path(out_dir, dataset_id, sha)
    if staging_path.exists():
        raw["staging_sha256"] = _file_sha256(staging_path)
        raw["records_staged"] = len(_read_jsonl(staging_path))
    else:
        raw["staging_sha256"] = None
        raw["records_staged"] = 0
    _atomic_write_json(path, raw)
    return True


# Iter-3 audit (F2b): the quarantine class carries its OWN acquisition
# evidence. Corpus and quarantine files share a (dataset, revision) key
# but can come from DIFFERENT harvest attempts; the corpus sidecar's pin
# flags describe the corpus attempt only. A quarantined record may
# inherit the corpus contribution's release eligibility via --revise
# only when this sidecar proves its own acquisition was pinned and its
# stream identity matches the corpus contribution's.
QUARANTINE_STAGING_CLASS = "quarantine"


def _quarantine_provenance_path(
    out_dir: Path, dataset_id: str, sha: Optional[str]
) -> Path:
    """The quarantine-class sidecar — same injective-stem naming as the
    corpus sidecar, inside the quarantine staging directory."""
    return (
        out_dir / "staging" / "quarantine"
        / f"{_staging_stem(dataset_id)}@{_dataset_sha_key(sha)}.provenance.json"
    )


def _write_quarantine_provenance(
    out_dir: Path,
    dataset_id: str,
    sha: Optional[str],
    *,
    split: str,
    config: Optional[str],
    records_staged: int,
    revision_pinned_preview: bool = False,
    revision_pinned_bulk: bool = False,
) -> None:
    """
    Iter-3 audit (F2b): record the acquisition evidence for the rows
    THIS attempt put in quarantine (pins + stream shape + content
    binding), beside the quarantine staging it describes. Written on
    every attempt that stages quarantine rows — including zero-clean-
    yield retries — because --revise consults it to decide whether a
    revised record's own source input was acquired under verified pinned
    evidence before it may enter the exportable corpus.
    """
    payload: Dict[str, Any] = {
        "schema": PROVENANCE_SCHEMA_VERSION,
        "staging_class": QUARANTINE_STAGING_CLASS,
        "dataset_id": dataset_id,
        "revision": _dataset_sha_key(sha),
        "split": split,
        "split_role": _source_split_role(split),
        "config": config,
        "source_row_locator": _SOURCE_ROW_LOCATOR,
        "records_staged": records_staged,
        "transform_version": HARVESTER_VERSION,
        "revision_pinned_preview": bool(revision_pinned_preview),
        "revision_pinned_bulk": bool(revision_pinned_bulk),
        "written_at": datetime.now(timezone.utc).isoformat(),
    }
    staging_path = _quarantine_staging_path(out_dir, dataset_id, sha)
    payload["staging_sha256"] = (
        _file_sha256(staging_path) if staging_path.exists() else None
    )
    _atomic_write_json(_quarantine_provenance_path(out_dir, dataset_id, sha), payload)


def _read_quarantine_provenance(
    out_dir: Path, dataset_id: str, sha: Optional[str]
) -> Optional[Dict[str, Any]]:
    """The quarantine sidecar for (dataset, revision), or None (legacy
    queue content / never written). Tolerant of JSON damage."""
    return _read_provenance_file(_quarantine_provenance_path(out_dir, dataset_id, sha))


def _sidecar_binding_holds(
    staging_path: Path, provenance: Optional[Dict[str, Any]]
) -> bool:
    """True when `provenance` describes the CURRENT bytes of
    `staging_path` (or when it records nothing to certify)."""
    if provenance is None or provenance.get("schema") != PROVENANCE_SCHEMA_VERSION:
        return True
    records = provenance.get("records_staged")
    if not isinstance(records, int) or isinstance(records, bool) or records < 0:
        return False
    actual = len(_read_jsonl(staging_path)) if staging_path.exists() else 0
    if actual != records:
        return False
    if records > 0:
        binding = provenance.get("staging_sha256")
        if not isinstance(binding, str) or binding != _file_sha256(staging_path):
            return False
    return True


def _staging_binding_holds(
    out_dir: Path, dataset_id: str, sha: Optional[str]
) -> bool:
    """Iter-3 audit (F2b): the corpus staging still matches its sidecar's
    recorded binding — the precondition --revise validates BEFORE it
    merges quarantine rows or refreshes the binding."""
    return _sidecar_binding_holds(
        _corpus_staging_path(out_dir, dataset_id, sha),
        _read_staging_provenance(out_dir, dataset_id, sha),
    )


def _quarantine_binding_holds(
    out_dir: Path, dataset_id: str, sha: Optional[str]
) -> bool:
    """The quarantine staging still matches its own sidecar's binding."""
    return _sidecar_binding_holds(
        _quarantine_staging_path(out_dir, dataset_id, sha),
        _read_quarantine_provenance(out_dir, dataset_id, sha),
    )


def _quarantine_sidecar_for(staging_path: Path) -> Path:
    """The quarantine sidecar path derived from a staging path (same
    injective stem, '.provenance.json' extension)."""
    return staging_path.with_name(staging_path.stem + ".provenance.json")


def _refresh_quarantine_binding(
    staging_path: Path, records: List[Dict[str, Any]]
) -> None:
    """Iter-3 audit (F2b): keep a quarantine sidecar's count/hash truthful
    after the --revise drain rewrote its staging file to the remainders.
    No sidecar -> nothing to refresh (legacy queue content stays
    unverified and is withheld by the inheritance gate).

    Iter-4 audit (F2b): this helper RE-BINDS the sidecar's content fields
    to the CURRENT queue bytes while PRESERVING the acquisition metadata
    (pin flags, stream shape) — so it may only be called when the caller
    has FIRST verified the PRE-drain queue against that same sidecar
    (_sidecar_binding_holds). Refreshing a mismatched queue would attach
    the prior attempt's pin evidence to replacement bytes and let a later
    revision pass certify them. When verification fails the caller leaves
    the prior sidecar unchanged; the mismatch then survives across
    retries and the queue stays ineligible."""
    sidecar = _quarantine_sidecar_for(staging_path)
    payload = _read_provenance_file(sidecar)
    if payload is None or payload.get("schema") != PROVENANCE_SCHEMA_VERSION:
        return
    payload["records_staged"] = len(records)
    payload["staging_sha256"] = (
        _file_sha256(staging_path) if staging_path.exists() else None
    )
    _atomic_write_json(sidecar, payload)


def _revision_inheritance_reason(
    corpus_evidence: Optional[Dict[str, Any]],
    quarantine_evidence: Optional[Dict[str, Any]],
) -> Optional[str]:
    """
    Iter-3 audit (F2b): why a quarantined record may NOT inherit the
    corpus contribution's release eligibility via --revise. None means
    the record's OWN source input carries verified pinned acquisition
    evidence whose stream identity matches the corpus contribution's.

    - corpus evidence absent/legacy, or already unpinned: nothing is
      being certified — the merge cannot upgrade it and the export gate
      blocks the corpus on its own terms (LEGACY_PROVENANCE /
      REVISION_UNPINNED) -> None
    - corpus pinned but the quarantine sidecar is missing: the record's
      acquisition is unverifiable -> "acquisition_evidence_missing"
    - quarantine attempt unpinned -> "acquisition_unpinned"
    - quarantine evidence names another dataset/revision -> "acquisition_evidence_mismatch"
    - quarantine split/config differs from the corpus contribution ->
      "stream_identity_mismatch" (a record from another stream cannot
      enter this contribution's export)
    """
    if corpus_evidence is None or corpus_evidence.get("schema") != PROVENANCE_SCHEMA_VERSION:
        return None
    corpus_pinned = (
        corpus_evidence.get("revision_pinned_preview") is True
        and corpus_evidence.get("revision_pinned_bulk") is True
    )
    if not corpus_pinned:
        return None
    if quarantine_evidence is None or quarantine_evidence.get("schema") != PROVENANCE_SCHEMA_VERSION:
        return "acquisition_evidence_missing"
    quarantine_pinned = (
        quarantine_evidence.get("revision_pinned_preview") is True
        and quarantine_evidence.get("revision_pinned_bulk") is True
    )
    if not quarantine_pinned:
        return "acquisition_unpinned"
    if (
        quarantine_evidence.get("dataset_id") != corpus_evidence.get("dataset_id")
        or quarantine_evidence.get("revision") != corpus_evidence.get("revision")
    ):
        return "acquisition_evidence_mismatch"
    norm = lambda v: None if v is None else str(v)
    if (
        str(quarantine_evidence.get("split")) != str(corpus_evidence.get("split"))
        or norm(quarantine_evidence.get("config")) != norm(corpus_evidence.get("config"))
    ):
        return "stream_identity_mismatch"
    return None


def _record_content_sha(record: Dict[str, Any]) -> Optional[str]:
    """Content identity of a staged record; None when it has no full_code."""
    code = record.get("full_code")
    if not isinstance(code, str) or not code:
        return None
    return _content_sha256(code)


def _record_surface_sha(record: Dict[str, Any]) -> str:
    """
    Iter4 audit (F2a): the SURFACE identity of an exported record — a
    canonical hash over EVERY field of the record as published in the
    view, not only full_code. The materialized views are the staging
    records serialized verbatim (compaction appends the staged dict
    unchanged), so both sides parse through json.loads and the canonical
    dump (sorted keys, compact separators) matches exactly when the
    records are identical. full_code alone is NOT sufficient: in a QA
    record full_code holds only the answer, so a stale question with the
    same answer — or a changed unit_tests payload with unchanged code —
    would otherwise pass the membership check as if it were the staged
    row. The target-only _record_content_sha remains the DEDUPLICATION
    rule (first-seen full_code wins); this is the export-surface rule.
    """
    return _content_sha256(
        json.dumps(record, sort_keys=True, ensure_ascii=True, separators=(",", ":"))
    )


def _staging_surface_shas(
    cat_dir: Path, dataset_id: str, sha: Optional[str]
) -> set:
    """
    Iter4 audit (F2a): the surface identities of the records physically
    staged for one contributor — the membership set the export gate
    applies to the MATERIALIZED view rows. A view row whose surface is
    not in this set was not produced by the staging the sidecar binds
    (e.g. a stale pre-compaction publication, or a row that shares an
    answer with the replacement but not the question). Deduplicated
    exports stay valid: staging may hold MORE rows than the views
    (global first-seen dedup drops duplicates), never fewer.
    """
    path = _corpus_staging_path(cat_dir, dataset_id, sha)
    if not path.exists():
        return set()
    return {_record_surface_sha(r) for r in _read_jsonl(path)}


def _export_surface_mismatch(
    records: List[Tuple[str, int, Optional[str], str]],
    cat_dir: Path,
    dataset_id: str,
    sha: Optional[str],
) -> List[Dict[str, Any]]:
    """
    Iter4 audit (F2a): the exported rows whose SURFACE is NOT backed by
    the sidecar-bound staging for this contributor. Membership is over
    the complete record — every exported field is in the membership key —
    so a same-answer/different-question row or a changed unit_tests
    payload fails exactly like a wholly stale row. Empty list means every
    materialized row traces to the qualified bytes (a deduplicated export
    is fine: staging may hold MORE rows than the views). A row without a
    computable content identity fails closed. The returned detail is
    capped so a large stale publication cannot bloat the report.
    """
    staged = _staging_surface_shas(cat_dir, dataset_id, sha)
    unsourced: List[Dict[str, Any]] = []
    for view_name, line_no, content_sha, surface_sha in records:
        if content_sha is None or surface_sha not in staged:
            unsourced.append({"view": view_name, "line": line_no})
    return unsourced[:20]


# NEAR-2: token classes EXCLUDED from the canonical content key — pure
# formatting noise (comment text, blank/structural newlines, indentation
# structure) that must NOT influence split ownership. Every other token's
# string is preserved verbatim (tokenize never rewrites tok.string), so
# string contents survive and any real token difference changes the key.
# ENCODING never appears on the generate_tokens (str) path and ENDMARKER
# carries no code text; both are skipped for belt-and-braces symmetry.
_CANONICAL_SKIP_TOKENS = frozenset(
    {
        tokenize.COMMENT,
        tokenize.NL,
        tokenize.NEWLINE,
        tokenize.INDENT,
        tokenize.DEDENT,
        tokenize.ENCODING,
        tokenize.ENDMARKER,
    }
)


def _canonical_content_key(text: str) -> str:
    """
    NEAR-2: canonical content identity for split ownership.

    Maps formatting variants of the same code — whitespace, indentation,
    comment and blank-line differences — to ONE key, without touching the
    stored full_code or the exact-content identity `_content_sha256`:
    tokenize the text and hash the token stream minus the formatting
    tokens (COMMENT/NL/NEWLINE/INDENT/DEDENT/ENCODING/ENDMARKER), joined
    with a single space. Token strings are preserved verbatim, so string
    contents are part of the key and a token difference always changes it
    (exact-identical code trivially shares the key).

    Corpus records are AST-verified upstream, so the tokenize path is the
    NORMAL path. Prose and short code tokenizes fine; the fallback is for
    text the tokenizer cannot stream — non-Python QA prose containing
    tokenizer-hostile characters (e.g. an unmatched quote) and invalid
    code: it keys on whitespace-normalized raw text — still pure and
    deterministic.

    The fallback signal is TWO-SHAPED, and both shapes are checked
    explicitly:
      - Python 3.12+ (including this repo's 3.14 runtime): the tokenizer
        RAISES (tokenize.TokenError / SyntaxError / IndentationError) on
        such text.
      - Python 3.11 is lenient: the same text tokenizes without raising
        and surfaces the garbage as ERRORTOKENs. Any non-whitespace
        ERRORTOKEN therefore means "this is not clean Python" and routes
        to the same fallback (whitespace-only ERRORTOKENs, which 3.11
        can emit for stray layout characters, are ignored). Valid
        Python — the AST-verified corpus — never produces a
        non-whitespace ERRORTOKEN, so this check changes NO corpus key
        on ANY interpreter (fingerprint-verified on 3.11 and 3.14); it
        exists because the leniency alone would make the documented
        "non-Python -> fallback" contract version-dependent (observed:
        3.14 key != 3.11 key for the same prose, before the explicit
        check).

    Canonical keys are PER-INTERPRETER by construction: the token stream
    itself is CPython-version dependent (PEP 701 f-string tokenization
    from 3.12; 3.11's CR leniency), so ~1.85% of the live corpus (253
    AST-valid records at the fingerprint measurement) keys differently
    on 3.11 than on 3.14. This is accepted, not hidden: the state DB and
    staging tree are environment-local, the production runtime is 3.14,
    and split ownership is stable within one environment. NO
    cross-interpreter key identity is claimed or guaranteed.

    Pure and idempotent: no globals, no I/O, same input -> same key.
    """
    tokens: Optional[List[str]] = []
    try:
        for tok in tokenize.generate_tokens(io.StringIO(text).readline):
            if tok.type == tokenize.ERRORTOKEN and tok.string.strip():
                # non-whitespace ERRORTOKEN (3.11 leniency): not clean
                # Python -> the documented fallback, same as raising
                tokens = None
                break
            if tok.type not in _CANONICAL_SKIP_TOKENS:
                tokens.append(tok.string)
    except (tokenize.TokenError, SyntaxError, IndentationError):
        tokens = None  # non-Python / invalid text -> fallback below
    if tokens is None:
        return hashlib.sha256(
            re.sub(r"\s+", " ", text).strip().encode("utf-8")
        ).hexdigest()
    return hashlib.sha256(" ".join(tokens).encode("utf-8")).hexdigest()


def _read_jsonl(path: Path) -> List[Dict[str, Any]]:
    """
    Tolerant JSONL read: blank or malformed lines (crash-torn writes from
    older runs) and non-object lines are skipped, never fatal.

    R-16 (L-5, carried R-10 audit (a) — BINDING pairing): line splitting
    is the NEWLINE-EXACT re.split model — a record line breaks ONLY on
    \\r\\n / \\r / \\n, never on \\f / \\v / \\x1c / \\x85 / U+2028 /
    U+2029. This is load-bearing since _atomic_write_jsonl switched to
    ensure_ascii=False: a raw U+2028 inside full_code now reaches the
    file as ONE character inside the JSON line, and str.splitlines()
    would have split the record IN HALF there (silent record
    corruption). The reader/writer pair changed in the same commit by
    design — never one without the other.
    """
    if not path.exists():
        return []
    records: List[Dict[str, Any]] = []
    for line in re.split(r"\r\n|\r|\n", path.read_text(encoding="utf-8")):
        line = line.strip()
        if not line:
            continue
        try:
            rec = json.loads(line)
        except json.JSONDecodeError:
            continue
        if isinstance(rec, dict):
            records.append(rec)
    return records


def _first_record(path: Path) -> Optional[Dict[str, Any]]:
    """
    First record of a JSONL file, or None (missing/empty/unreadable).

    Line splitting note (R-16): plain file iteration splits only on the
    universal-newline set (\\n / \\r / \\r\\n) — it does NOT break on
    \\f / U+2028 / U+0085 the way str.splitlines() does — so this
    reader is already newline-exact and needs no re.split conversion;
    JSON strings can never contain a raw \\r/\\n (json.dumps escapes
    both), so the record boundaries here are exactly the writer's.
    """
    if not path.exists():
        return None
    try:
        with open(path, "r", encoding="utf-8") as fh:
            for line in fh:
                line = line.strip()
                if not line:
                    continue
                rec = json.loads(line)
                return rec if isinstance(rec, dict) else None
    except (json.JSONDecodeError, OSError):
        return None
    return None


def _atomic_write_jsonl(path: Path, records: List[Dict[str, Any]]) -> None:
    """
    Durable atomic JSONL write: temp file + flush + fsync + os.replace, so a
    crash mid-write can never leave a torn staging/materialized file and
    readers only ever observe the old or the new file, never a mix.

    R-16 (L-5): record lines are written with ensure_ascii=False —
    non-ASCII content (the corpus is multilingual-adjacent) lands as
    its own UTF-8 bytes instead of a ~6x-inflated \\uXXXX escape
    sequence. PAIRED change (carried R-10 audit (a), binding): the
    three line-splitting readers no longer use str.splitlines() —
    U+2028/U+0085/U+2029/\\f would otherwise split a raw-Unicode
    record line mid-record. See _read_jsonl for the newline-exact
    contract. Scope note, deliberate: the MANIFEST writer
    (_atomic_write_json) and the state DB's schema_json keep the
    ASCII-escaped default — both are consumed by whole-text
    json.loads, never line-split, so the hazard class does not apply
    and their bytes stay stable.
    """
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_name(path.name + ".tmp")
    with open(tmp, "w", encoding="utf-8") as fh:
        for rec in records:
            fh.write(json.dumps(rec, ensure_ascii=False) + "\n")
        fh.flush()
        os.fsync(fh.fileno())
    os.replace(tmp, path)


def _atomic_write_json(path: Path, payload: Dict[str, Any]) -> None:
    """
    Durable atomic JSON document write (R-9): the same temp + flush + fsync +
    os.replace discipline as _atomic_write_jsonl, for the handoff manifest.
    The manifest is rewritten incrementally after every attempted category,
    so atomicity is what guarantees the on-disk manifest is always EITHER
    the previous complete state or the new one — never a torn mix — even if
    the process dies mid-write.
    """
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_name(path.name + ".tmp")
    with open(tmp, "w", encoding="utf-8") as fh:
        fh.write(json.dumps(payload, indent=2) + "\n")
        fh.flush()
        os.fsync(fh.fileno())
    os.replace(tmp, path)


def _has_superseded_corpus_staging(out_dir: Path, ds_id: str, sha: Optional[str]) -> bool:
    """
    R-16 (carried R-6 audit (a)/R-9): True when this dataset has corpus
    staging files from a revision OTHER than `sha` — the pre-purge
    state the purge-event flag must be gated on. A version bump that
    yields zero records flags version_bump_purged_to_zero only when
    there WAS a corpus contribution to purge; a zero-to-zero transition
    (previous version staged nothing — a rejection, a pre-R-8 row, an
    externally emptied tree) is not a purge event and must not wear
    the flag. Quarantine-class superseded files do not count: the flag
    reports the CORPUS contribution dropping to zero, and a dataset
    whose old version only ever quarantined never had one.
    """
    staging = out_dir / "staging"
    if not staging.exists():
        return False
    prefix = _staging_stem(ds_id) + "@"
    keep = f"{prefix}{_dataset_sha_key(sha)}.jsonl"
    return any(path.name != keep for path in staging.glob(prefix + "*.jsonl"))


def _sweep_crash_tmp_files(out_dir: Path) -> List[str]:
    """
    R-16 (carried R-6 audit (c)): sweep EVERY crash-torn temp file from
    this category's staging tree — *.jsonl.tmp from interrupted
    _atomic_write_jsonl writes, *.corrupt.tmp from interrupted
    _atomic_write_lines writes — and report them as one bounded
    staging_warnings entry per class dir. Safe by construction: atomic
    writes rename their .tmp within one function call on the single
    writer thread, and runs are serialized by the run lockfile, so any
    .tmp observed at category start is residue from a crashed process,
    never a peer writer's in-flight file. (The per-dataset purge's
    prefix-scoped .tmp sweep stays for the mid-run path; this sweep
    covers OTHER datasets' leftovers, which the purge never revisits.)
    """
    warnings: List[str] = []
    for sub in (out_dir / "staging", out_dir / "staging" / "quarantine"):
        if not sub.exists():
            continue
        leftovers = sorted(sub.glob("*.tmp"))
        for path in leftovers:
            path.unlink()
        if leftovers:
            warnings.append(
                f"swept {len(leftovers)} crash-torn temp file(s): "
                + ", ".join(path.name for path in leftovers[:10])
                + (" ..." if len(leftovers) > 10 else "")
            )
    return warnings


def _purge_superseded_staging(out_dir: Path, ds_id: str, sha: Optional[str]) -> None:
    """
    R-2: on re-harvest of dataset X, delete X's superseded staging (corpus
    AND quarantine classes) plus orphan temp files. Runs after this
    version's staging write and before record_result commits the new
    version — so a crash anywhere in the sequence leaves the DB pointing at
    a version whose staging is consistent, and the next needs_harvest pass
    re-heals. Called for every dataset whose row loop completed, even when
    nothing was staged (a version bump that drops all content must purge).
    The injective _staging_stem prefix guarantees the glob can only ever
    match THIS dataset's files (QAQC F-1: the sanitized prefix alone
    collides across distinct dataset ids).
    """
    prefix = _staging_stem(ds_id) + "@"
    keep = f"{prefix}{_dataset_sha_key(sha)}"
    for sub in (out_dir / "staging", out_dir / "staging" / "quarantine"):
        if not sub.exists():
            continue
        for path in list(sub.glob(prefix + "*.jsonl")):
            if path.name != keep + ".jsonl":
                path.unlink()
        for path in list(sub.glob(prefix + "*.jsonl.tmp")):
            path.unlink()
    # P0-1: the provenance sidecars ride the same superseded-version rule
    # (only the corpus class carries sidecars, but the glob stays scoped to
    # the same injective prefix).
    staging_root = out_dir / "staging"
    if staging_root.exists():
        for path in list(staging_root.glob(prefix + "*.provenance.json")):
            if path.name != keep + ".provenance.json":
                path.unlink()
        for path in list(staging_root.glob(prefix + "*.provenance.json.tmp")):
            path.unlink()
    # Iter-3 audit (F2b): the QUARANTINE class carries its own acquisition
    # sidecars — they ride the same superseded-version purge.
    quarantine_root = out_dir / "staging" / "quarantine"
    if quarantine_root.exists():
        for path in list(quarantine_root.glob(prefix + "*.provenance.json")):
            if path.name != keep + ".provenance.json":
                path.unlink()
        for path in list(quarantine_root.glob(prefix + "*.provenance.json.tmp")):
            path.unlink()


def _reconcile_staging_versions(out_dir: Path, category: str, state_db: HarvesterStateDB) -> List[str]:
    """
    R-2 self-healing: drop staging files left behind by a run that crashed
    between its staging write and the superseded-version purge. A staging
    file is definitely superseded when the state DB records a COMPLETED
    harvest (status HARVESTED) of the same dataset at a different revision
    AND that authorized revision's staging file physically exists (never
    delete content when the authorized file is missing — externally
    corrupted states stay conservative).

    R-9 observability: returns human-readable warnings for UNATTRIBUTABLE
    staging files — no readable first record (crash-torn, externally
    corrupted, or empty). Such files are deliberately left in place
    (compaction still reads their salvageable lines; deletion is reserved
    for the superseded-version rule), so without this return value they
    were silent corpus debt. Line-level tears inside an otherwise
    readable file are skipped by _read_jsonl and stay silent here — that
    surface belongs to R-6's optional .corrupt hygiene pass.

    ORPHAN POLICY (R-2 iteration 2, QAQC F-1): staging files whose names do
    not start with their records' dataset injective stem — i.e. files
    written by iteration-1-era code with the old, non-injective
    <sanitized-prefix>@<sha> names — are RE-HOMED onto that dataset's
    injective stem: atomically renamed when the target is free, or merged
    into it (content-deduped, the target's existing records authoritative)
    when it already exists. Re-homing preserves the content (no loss
    vector) while restoring purge/versioning control over the file; a file
    whose first record cannot be parsed is left untouched (never deleted
    here — deleting content is reserved for the superseded-version rule
    above, which requires a live DB-authorized replacement).
    """
    warnings: List[str] = []
    staging_dir = out_dir / "staging"
    if not staging_dir.exists():
        return warnings
    for class_dir in (staging_dir, staging_dir / "quarantine"):
        if not class_dir.exists():
            continue
        for path in list(class_dir.glob("*.jsonl")):
            record = _first_record(path)
            if record is None:
                # Unattributable: left in place (compaction still reads it);
                # surfaced to the caller's category summary (R-9).
                warnings.append(
                    "unattributable staging file (no readable first record;"
                    f" left in place): {path.name}"
                )
                continue
            ds_id = str(record.get("source_dataset") or "unknown")
            stem_prefix = _staging_stem(ds_id) + "@"
            effective = path
            if not path.name.startswith(stem_prefix):
                # Orphan from the pre-injective-stem era: re-home it.
                file_sha = _staging_sha_key_from_name(path.name) or _dataset_sha_key(None)
                target = class_dir / f"{stem_prefix}{file_sha}.jsonl"
                if target != path:
                    if target.exists():
                        existing = {_record_content_sha(r): r for r in _read_jsonl(target)}
                        merged = list(existing.values())
                        for rec in _read_jsonl(path):
                            content_sha = _record_content_sha(rec)
                            if content_sha is not None and content_sha not in existing:
                                merged.append(rec)
                        _atomic_write_jsonl(target, merged)
                        path.unlink()
                    else:
                        os.replace(path, target)
                    effective = target
            # superseded-version check on the (possibly re-homed) file
            row = state_db.dataset_row(ds_id, category)
            if row is None or row.get("status") != "HARVESTED":
                continue
            file_sha = _staging_sha_key_from_name(effective.name)
            authorized_sha = _dataset_sha_key(row.get("sha"))
            if file_sha is None or file_sha == authorized_sha:
                continue
            if (class_dir / f"{stem_prefix}{authorized_sha}.jsonl").exists():
                effective.unlink()
    return warnings


def _ingest_legacy_records(
    records: List[Dict[str, Any]],
    known_content: Dict[str, Dict[str, Any]],
    out_dir: Path,
    category: str,
    state_db: HarvesterStateDB,
    staging_path_fn: Callable[[Path, str, Optional[str]], Path],
) -> None:
    """
    Groups append-era records by source_dataset (content-hash deduped, both
    within the group and against `known_content` — content already staged)
    and writes them into per-(dataset, sha) staging, stamped with the
    dataset revision recorded in the state DB. Idempotent: re-running on a
    partially migrated tree converges without duplicating lines.
    """
    groups: Dict[str, Dict[str, Dict[str, Any]]] = {}
    for rec in records:
        content_sha = _record_content_sha(rec)
        if content_sha is None or content_sha in known_content:
            continue
        ds_id = str(rec.get("source_dataset") or "unknown")
        groups.setdefault(ds_id, {})
        groups[ds_id].setdefault(content_sha, rec)

    for ds_id, recs in groups.items():
        row = state_db.dataset_row(ds_id, category)
        sha = (row or {}).get("sha")
        harvested_at = (row or {}).get("updated_at") or datetime.now(timezone.utc).isoformat()
        path = staging_path_fn(out_dir, ds_id, sha)
        existing = {_record_content_sha(r): r for r in _read_jsonl(path)}
        merged = list(existing.values()) + [r for cs, r in recs.items() if cs not in existing]
        for rec in merged:
            rec.setdefault("sha", _dataset_sha_key(sha))
            rec.setdefault("harvested_at", harvested_at)
        _atomic_write_jsonl(path, merged)


def _migrate_legacy_tree(out_dir: Path, category: str, state_db: HarvesterStateDB) -> None:
    """
    R-2 migration (binding handoff (b)): ingest an append-era output tree
    into the versioned staging layout.

    A legacy line is a materialized record without the R-2 `sha` field.
    Legacy train/eval lines become corpus staging; legacy quarantine lines
    become quarantine staging; both are content-hash deduped, collapsing
    iter-1/backfill duplicate lines. Migration NEVER touches the legacy
    files themselves — compaction replaces them from staging right after.
    A harvest_meta flag makes the scan one-shot; a crash mid-migration
    leaves the flag unset and the legacy lines intact, so re-detection
    re-ingests idempotently. Phantom presence rows (claims with no physical
    backing) are then repaired structurally by compaction's presence
    rebuild.
    """
    flag_key = f"legacy_tree_ingested:{category}"
    if state_db.get_meta(flag_key) is not None:
        return

    legacy_corpus: List[Dict[str, Any]] = []
    for name in ("train.jsonl", "eval.jsonl"):
        legacy_corpus += [r for r in _read_jsonl(out_dir / name) if not r.get("sha")]
    legacy_quarantine = [r for r in _read_jsonl(out_dir / "quarantine.jsonl") if not r.get("sha")]

    if not legacy_corpus and not legacy_quarantine:
        state_db.set_meta(flag_key, datetime.now(timezone.utc).isoformat())
        return

    known_corpus: Dict[str, Dict[str, Any]] = {}
    for path in _corpus_staging_files(out_dir):
        for rec in _read_jsonl(path):
            content_sha = _record_content_sha(rec)
            if content_sha is not None:
                known_corpus.setdefault(content_sha, rec)
    known_quarantine: Dict[str, Dict[str, Any]] = {}
    for path in _quarantine_staging_files(out_dir):
        for rec in _read_jsonl(path):
            content_sha = _record_content_sha(rec)
            if content_sha is not None:
                known_quarantine.setdefault(content_sha, rec)

    _ingest_legacy_records(legacy_corpus, known_corpus, out_dir, category, state_db, _corpus_staging_path)
    _ingest_legacy_records(legacy_quarantine, known_quarantine, out_dir, category, state_db, _quarantine_staging_path)
    state_db.set_meta(flag_key, datetime.now(timezone.utc).isoformat())


def _compact_category(out_dir: Path, category: str, state_db: HarvesterStateDB, holdout_ratio: float) -> None:
    """
    R-2 (C-2): materialize train/eval/quarantine.jsonl (and, since R-6,
    the revised.jsonl derived view of reintegrated records) from the
    staging set.

    - Staging is the source of truth; the split files are derived views,
      rewritten atomically (write-temp-then-replace), so a crash mid-
      compaction can never leave a torn split file — the next run's
      start-of-category compaction heals it.
    - Content-level dedup: identical sha256(full_code) is physically
      impossible to duplicate in the materialized output (compaction is the
      ultimate dedup authority — it also collapses any staging duplicates).
    - The split side of every record comes from its CANONICAL content's
      ownership claim (NEAR-2): the first-seen content sha for a canonical
      key (formatting-insensitive _canonical_content_key) owns the key,
      and every formatting variant follows the owner's claimed split —
      whitespace/indentation/comment variants of the same code can never
      straddle train/eval. Unique records own themselves, so their split
      is unchanged. claimless owner content (legacy migration) is
      assigned and claimed here. content_index is NEVER rebuilt or
      purged; canonical_owner is claimed once per key, never rewritten.
    - The content_category presence ledger is rebuilt from this category's
      materialized corpus — a derived cache — which structurally repairs
      phantom presence rows (claims with no physical backing).
    - HARDEN-1: the exclusion ledgers are DURABLE here. The retired and
      deferred (dataset, category) rows for THIS category are read once
      per compaction (two list queries, never per record) and staging
      records whose source_dataset is excluded are dropped BEFORE the
      content-dedup slot is consumed — so an excluded row can neither
      materialize into train/eval/revised, nor claim a dedup slot or a
      canonical/split claim that a surviving record would then follow,
      nor enter the presence rebuild. Scope is exactly (dataset,
      category): retirement/deferral in another category never filters
      here. The ledgers are READ-ONLY to compaction (never mutated);
      staging, sidecars and the quarantine work queue stay untouched —
      the ruling stands even though the bytes remain, and the --revise
      reintegration path (which ends in this compaction) is covered by
      the same choke point. Non-excluded behavior (exact dedup, NEAR-2
      canonical ownership, split assignment, revised view) is
      unchanged: with both ledgers empty this is the previous loop.
    - Called at category start (reconcile a crashed prior run) and at
      category end (files are current when harvest_category returns).
    """
    # HARDEN-1: exclusion sets for THIS category, read once per
    # compaction (no per-row DB query). The dataset identity is compared
    # in exactly the presence-row projection form (source_dataset or
    # "unknown"), so a record is dropped iff its (dataset, category)
    # stands in either ledger.
    excluded_sources = {
        row["dataset_id"] for row in state_db.list_retired_sources([category])
    } | {
        row["dataset_id"] for row in state_db.list_deferred_sources([category])
    }

    corpus: Dict[str, Dict[str, Any]] = {}
    for path in _corpus_staging_files(out_dir):
        for rec in _read_jsonl(path):
            if str(rec.get("source_dataset") or "unknown") in excluded_sources:
                continue
            content_sha = _record_content_sha(rec)
            if content_sha is None or content_sha in corpus:
                continue
            corpus[content_sha] = rec

    train_records: List[Dict[str, Any]] = []
    eval_records: List[Dict[str, Any]] = []
    presence_rows: List[Tuple[str, str, str, str]] = []
    now = datetime.now(timezone.utc).isoformat()
    for content_sha, rec in corpus.items():
        # NEAR-2: split ownership at the CANONICAL-content level.
        # Formatting variants of the same code (whitespace / indentation /
        # comment differences -> one canonical key) share ONE owner: the
        # first-seen variant in this deterministic staging order claims the
        # canonical key, and every later variant follows the OWNER's
        # exact-content split claim. Unique records own themselves (their
        # first-seen content sha IS the owner), so their split is exactly
        # what it was before NEAR-2. Variants are never deleted or merged;
        # presence rows keep each record's OWN exact sha, and the exact-
        # content dedup guard above is untouched.
        canonical_key = _canonical_content_key(rec["full_code"])
        owner_sha = state_db.lookup_canonical_owner(canonical_key)
        if owner_sha is None:
            state_db.claim_canonical_owner(canonical_key, content_sha)
            owner_sha = content_sha
        claim = state_db.lookup_content(owner_sha)
        if claim is not None:
            split = claim["split"]
        else:
            split = "eval" if is_eval_holdout(rec, holdout_ratio) else "train"
            state_db.claim_content(owner_sha, split, str(rec.get("source_dataset") or "unknown"), category)
        (eval_records if split == "eval" else train_records).append(rec)
        ds_id = str(rec.get("source_dataset") or "unknown")
        seen_at = str(rec.get("harvested_at") or now)
        presence_rows.append((content_sha, category, ds_id, seen_at))

    quarantine_records: List[Dict[str, Any]] = []
    quar_seen: set = set()
    for path in _quarantine_staging_files(out_dir):
        for rec in _read_jsonl(path):
            content_sha = _record_content_sha(rec)
            if content_sha is None or content_sha in quar_seen:
                continue
            quar_seen.add(content_sha)
            quarantine_records.append(rec)

    # R-6: revised.jsonl is the derived view of reintegrated records —
    # exactly the corpus-staged records carrying a revision_log dict,
    # in the same first-seen order as the corpus materialization above.
    revised_records = [rec for rec in corpus.values() if isinstance(rec.get("revision_log"), dict)]

    _atomic_write_jsonl(out_dir / "train.jsonl", train_records)
    _atomic_write_jsonl(out_dir / "eval.jsonl", eval_records)
    _atomic_write_jsonl(out_dir / "quarantine.jsonl", quarantine_records)
    _atomic_write_jsonl(out_dir / "revised.jsonl", revised_records)
    state_db.rebuild_category_presence(category, presence_rows)


# ---------------------------------------------------------------------------
# R-6 (H-2): the revision stage — quarantine as a WORK QUEUE.
#
# The harvest loop's job ends at classification: stale records are routed
# into per-(dataset, sha) quarantine staging and never claimed (R-4
# invariant). This section is the other half of the product's stated
# "revise to the latest standard" purpose: a --revise pass drains that
# staging set. It is a corpus-MAINTENANCE operation, strictly outside
# harvest_category — no discovery, no LLM, no dataset streams; it needs
# only the config, the state DB, and the staging tree.
#
# Semantics, in pass order:
#
#   WORK QUEUE. The unit of work is one quarantine staging file
#   (<stem>@<sha>.jsonl under staging/quarantine/) — the queue slot for
#   one (dataset, revision). A record leaves the queue by being
#   REINTEGRATED (revised + re-audited FRESH + staged into corpus) or by
#   being resolved as an exact duplicate of content the corpus already
#   owns (its modern form is already present — drained without a new
#   corpus row, counted by the existing duplicates_skipped counter).
#   A record that cannot be fixed keeps its slot, restamped with a
#   bounded revision_attempted marker ({"at": <UTC ISO>, "rules": [...]}):
#   one attempt pass per run — the marker is overwritten, never
#   accumulated, and there is NO attempt-counter schema in the state DB.
#
#   CODEMODS are deterministic and DERIVED from DEPRECATED_SYMBOLS — the
#   same single source of truth the R-7 detector uses — so the rewrite
#   set and the detection set cannot drift apart (a pinned test walks
#   every symbol: each detector-flagged snippet must be cleared by the
#   codemod). The rewrite is token-level (tokenize), splicing only the
#   matched token spans back into the original text: strings, comments,
#   and all other formatting survive byte-for-byte, mirroring R-7's
#   AST-only philosophy (a string containing ".iteritems(" is just text).
#   libcst was considered and DECLINED for now: it is a new dependency
#   (cycle safety rail: auditor approval required) and buys nothing over
#   tokenize for this span-replacement rule set; revisit only if future
#   rules need type-aware inference (see the future-rules note below).
#
#   RE-AUDIT. Every candidate flows through check_freshness — the R-7
#   checker (or the external auditor when installed) is the single
#   freshness authority; codemod output is never trusted to be fresh.
#   Records whose content did not change are NOT re-audited: the
#   quarantine decision on identical content came from the same
#   deterministic checker, and re-admitting unchanged stale content
#   would be a reclassification, not a revision. An external revisor's
#   successful no-change return is likewise authoritative (an exception
#   in the hook, however, is a bug rather than a verdict: the built-in
#   codemod then runs for that record and the failure is counted into
#   staging_warnings — no silent degradation).
#
#   REINTEGRATION = FRESH WRITE (verified: NO extra bookkeeping). The
#   revised record keeps its dataset provenance (source_dataset, sha)
#   and gains revision_log {"rules", "revised_at", "source_dataset",
#   "source_sha"}; its full_code is NEW content -> a new sha256 -> the
#   normal R-4 machinery handles it with zero special cases: presence
#   consult (duplicates skip the write), content_index lookup/claim
#   (split owned on first write), stage into the dataset's own corpus
#   staging file, then claim_category_occurrence. Compaction then
#   materializes train/eval placement and rebuilds the presence ledger
#   (its derived-cache rebuild is the authority). No new table, no new
#   column, no schema bump — confirmed against the R-2/R-4 invariants.
#   Ordering follows the R-2 stage-then-commit discipline: corpus
#   staging is durable BEFORE the quarantine drain rewrite, so a crash
#   anywhere re-processes the undrained queue and converges via the
#   duplicate consult (idempotent by construction).
#
#   QUEUE DRAIN. After all revised records are staged, each touched
#   quarantine file is atomically rewritten with only its still-stale
#   records (existing _atomic_write_jsonl); a file whose records all
#   left the queue is unlinked (an empty queue slot is no file at all —
#   a deliberately different policy from corpus storage, where an
#   externally-emptied file is left to the reconcile warning channel).
#   materialized quarantine.jsonl then reflects the remainder via the
#   end-of-pass compaction. Re-running --revise on a drained queue is a
#   true no-op: no queue files, no reads that matter, no writes.
#
#   .corrupt HYGIENE (carried R-2, R-9 channel). Line-level tears —
#   non-blank lines that are not valid JSON objects, from crash-torn or
#   externally corrupted staging — are moved out of every staging file
#   this pass reads (both classes: corpus scan and quarantine queue)
#   into <name>.corrupt (ordered-dedup merge, atomic), the staging file
#   is rewritten without them, and one staging_warnings entry per file
#   is emitted. The .corrupt file preserves the raw torn lines verbatim
#   for inspection; re-detecting the same line on a crashed pass
#   re-merges nothing (dedup by line text). This closes the R-9-noted
#   observability gap ("line-level tears = R-6 .corrupt hygiene"): the
#   debt is now visible instead of silently skipped by _read_jsonl.
#
#   FUTURE RULES (documented, deliberately NOT implemented): .has_key(k)
#   -> `k in d` and py2 print statements are out of scope — both need
#   argument/line rewrites that a span-splice cannot express safely,
#   and NEITHER is in DEPRECATED_SYMBOLS, so the R-7 detector never
#   quarantines them and a codemod rule would be dead code today. Add
#   them to DEPRECATED_SYMBOLS + the rule tables TOGETHER (the sync
#   test enforces the pairing) if detector coverage is ever extended.
#
#   License-stamping revisit (carried R-9 "revisit at R-6's
#   revised-record shape"): DECIDED — revision_log does NOT reopen the
#   per-record license question. Revised records keep their dataset
#   provenance fields (source_dataset, sha, harvested_at), so the R-9
#   ruling stands unchanged: license is a dataset-REVISION property,
#   joinable via source_dataset + sha, and revision_log documents the
#   REVISION (rules + timestamp + origin), not compliance.
# ---------------------------------------------------------------------------

# Replacement names for BARE deprecated symbols (method-call form). A
# dotted symbol's replacement is simply its attr (np.bool -> bool); a
# bare method's modern equivalent is this explicit table. A symbol in
# DEPRECATED_SYMBOLS absent from both derivations makes _codemod_rules
# raise — loud by design (R-7 contract style): a detector symbol the
# codemod cannot fix would strand every matching record in the queue.
_BARE_METHOD_REPLACEMENTS = {"iteritems": "items"}

# Rule id used when the external revisor revises but does not report
# which rules it applied (bounded, single string).
_EXTERNAL_REVISION_RULE_ID = "external:audit_and_revise.revise_python_record"

# Harvested_datasets statuses re-recordable by a reintegration (the
# completed-row-loop family — see the taxonomy block's reintegration
# note for the exclusions and their rationale).
_REINTEGRATION_ROW_STATUSES = ("HARVESTED", "HARVESTED_DUP_ONLY", "HARVESTED_EMPTY", "YIELD_EXHAUSTED")


def _codemod_rules() -> Tuple[Dict[str, Dict[str, Any]], Dict[str, Dict[str, Any]]]:
    """
    Derives the deterministic codemod rule set from DEPRECATED_SYMBOLS
    (single source of truth, shared with the R-7 detector via
    _deprecated_symbol_patterns — the two sets stay in sync by
    construction, and a pinned test walks every symbol).

    Returns (dotted, bare):
      dotted — attr name -> {"aliases": qualifier set, "replacement":
               the bare attr, "rule_id": "<symbol>-><attr>"}. Both
               spelled qualifier forms (np. / numpy.) are rewritten.
      bare   — method name -> {"replacement", "rule_id"}; the rule
               matches only the method-call form `.name(` — exactly the
               R-7 detector's grammar (Call on an Attribute), so a bare
               reference without a call is never touched.

    Raises ValueError naming the symbol when a bare DEPRECATED_SYMBOLS
    entry has no documented replacement.
    """
    dotted_attrs, bare_syms = _deprecated_symbol_patterns()
    unknown = sorted(sym for sym in bare_syms if sym not in _BARE_METHOD_REPLACEMENTS)
    if unknown:
        raise ValueError(
            "no codemod replacement defined for bare deprecated symbol(s): "
            + ", ".join(unknown)
            + " — add them to _BARE_METHOD_REPLACEMENTS (the codemod set must"
            " cover every DEPRECATED_SYMBOLS entry)"
        )
    dotted: Dict[str, Dict[str, Any]] = {}
    # sorted() for a deterministic rule_id when two spellings map to the
    # same attr (np.bool / numpy.bool share the "bool" rule).
    for symbol in sorted(DEPRECATED_SYMBOLS):
        if "." not in symbol:
            continue
        attr = symbol.split(".", 1)[1]
        if attr not in dotted_attrs:
            continue
        dotted.setdefault(
            attr,
            {
                "aliases": dotted_attrs[attr],
                "replacement": attr,
                "rule_id": f"{symbol}->{attr}",
            },
        )
    bare = {
        sym: {"replacement": _BARE_METHOD_REPLACEMENTS[sym], "rule_id": f"{sym}->{_BARE_METHOD_REPLACEMENTS[sym]}"}
        for sym in bare_syms
    }
    return dotted, bare


def _apply_token_edits(source: str, edits: List[Tuple[Tuple[int, int], Tuple[int, int], str]]) -> str:
    """
    Splices token-span edits back into the original text. Every edit is a
    (start, end, replacement) pair of tokenize positions; edits produced
    by _rewrite_deprecated_code are always single-line and disjoint, so
    the splice preserves every other byte of the source exactly —
    comments, strings, spacing, line endings, everything.

    Line splitting is on "\n" only (NOT str.splitlines, which also
    breaks on \\f / \\v / \\x1c that tokenize does not treat as line
    terminators — misaligned rows would splice into the wrong line).
    """
    if not edits:
        return source
    by_row: Dict[int, List[Tuple[int, int, str]]] = {}
    for start, end, replacement in edits:
        by_row.setdefault(start[0], []).append((start[1], end[1], replacement))
    lines = source.split("\n")
    for row_idx, row_edits in by_row.items():
        # Rows are 1-based in tokenize positions; a harvested record can
        # never reference a row past its own text, but stay defensive.
        if not (1 <= row_idx <= len(lines)):
            continue
        line = lines[row_idx - 1]
        for col_start, col_end, replacement in sorted(row_edits, reverse=True):
            line = line[:col_start] + replacement + line[col_end:]
        lines[row_idx - 1] = line
    return "\n".join(lines)


def _rewrite_deprecated_code(source: str) -> Tuple[str, List[str]]:
    """
    Deterministic token-level codemod for one record's full_code (R-6).

    Walks the tokenize stream for the DEPRECATED_SYMBOLS grammar:
      - dotted:  NAME <np|numpy> OP"." NAME <attr>   -> replaced by the
                 bare attr name (bool / int) — the whole qualifier span
                 is spliced out. Parity guard (R-16, carried R-6
                 audit (e)): the qualifier must be in NAME position —
                 a token preceded by '.' is an ATTRIBUTE (x.np.bool),
                 which the R-7 AST detector never flags (its
                 ast.Attribute match requires node.value to be an
                 ast.Name), so the codemod must not rewrite it either;
                 detector and rewriter stay one grammar.
      - bare:    OP"." NAME <iteritems> OP"("        -> the method name
                 is replaced (items); only the called-method form
                 matches, mirroring the R-7 detector exactly.
    STRING and COMMENT tokens are never inspected, so text that merely
    mentions a deprecated API survives byte-for-byte.

    Returns (rewritten_source, sorted unique rule ids applied). Never
    raises: untokenizable source (SyntaxError-class quarantines) is
    returned unchanged with [] — the record simply keeps its queue slot.
    """
    if not isinstance(source, str) or not source:
        return (source if isinstance(source, str) else ""), []
    try:
        tokens = list(tokenize.generate_tokens(io.StringIO(source).readline))
    except (tokenize.TokenError, SyntaxError, ValueError):
        return source, []
    dotted, bare = _codemod_rules()
    # alias name -> {attr name: rule} for the dotted grammar
    alias_index: Dict[str, Dict[str, Dict[str, Any]]] = {}
    for attr, rule in dotted.items():
        for alias in rule["aliases"]:
            alias_index.setdefault(alias, {})[attr] = rule
    edits: List[Tuple[Tuple[int, int], Tuple[int, int], str]] = []
    applied: set = set()
    i = 0
    while i < len(tokens):
        tok = tokens[i]
        if tok.type != tokenize.NAME:
            i += 1
            continue
        attrs_for_alias = alias_index.get(tok.string)
        if (
            attrs_for_alias is not None
            and i + 2 < len(tokens)
            and tokens[i + 1].type == tokenize.OP
            and tokens[i + 1].string == "."
            and tokens[i + 2].type == tokenize.NAME
            and tokens[i + 2].string in attrs_for_alias
            # R-16 parity guard (carried R-6 audit (e)): a qualifier
            # preceded by '.' is an attribute of something else
            # (x.np.bool / self.np.int) — the R-7 AST detector never
            # flags that shape (node.value is ast.Attribute, not
            # ast.Name), so the codemod must skip it too. Without this
            # guard the token grammar was WIDER than the detector's,
            # and a rewrite could alter code the detector classifies
            # as fresh (a parity divergence, not a bug fix).
            and not (
                i > 0
                and tokens[i - 1].type == tokenize.OP
                and tokens[i - 1].string == "."
            )
        ):
            rule = attrs_for_alias[tokens[i + 2].string]
            # Splice out "np . bool" -> "bool": the replacement occupies
            # the whole three-token span.
            edits.append((tok.start, tokens[i + 2].end, rule["replacement"]))
            applied.add(rule["rule_id"])
            i += 3
            continue
        bare_rule = bare.get(tok.string)
        if (
            bare_rule is not None
            and i > 0
            and i + 1 < len(tokens)
            and tokens[i - 1].type == tokenize.OP
            and tokens[i - 1].string == "."
            and tokens[i + 1].type == tokenize.OP
            and tokens[i + 1].string == "("
        ):
            edits.append((tok.start, tok.end, bare_rule["replacement"]))
            applied.add(bare_rule["rule_id"])
            i += 1
            continue
        i += 1
    return _apply_token_edits(source, edits), sorted(applied)


def _coerce_external_revision_result(result: Any, original_code: Any) -> Optional[Tuple[str, List[str]]]:
    """
    Normalizes the external revisor's return into (revised_code,
    rule_ids), or None when it offered no revision. Accepted shapes
    (the package is absent here, so the contract is deliberately
    generous and documented as untested-external): a revised record
    dict, or a (record, rules) tuple where rules is a list of strings.
    A result whose full_code is missing or identical to the original is
    "no revision", never an error.
    """
    if isinstance(result, tuple) and len(result) == 2 and isinstance(result[0], dict):
        revised, info = result[0], result[1]
    elif isinstance(result, dict):
        revised, info = result, None
    else:
        return None
    code = revised.get("full_code")
    if not isinstance(code, str) or code == original_code:
        return None
    rules: List[str] = []
    if isinstance(info, (list, tuple)) and info and all(isinstance(item, str) for item in info):
        rules = [str(item) for item in info]
    return code, (rules or [_EXTERNAL_REVISION_RULE_ID])


def _external_revise_full_code(record: Dict[str, Any]) -> Tuple[Optional[str], List[str], bool]:
    """
    Calls the external revisor when it is available (HAS_FRESHNESS_AUDITOR
    and an importable revise_python_record). Returns
    (revised_code_or_None, rule_ids, failed).

    failed=True means the hook RAISED — an implementation bug, not a
    verdict: the caller degrades to the built-in codemod for that record
    and counts the failure. A successful call is authoritative even when
    it revises nothing (no built-in fallback on success — the external
    package's judgment wins while it is functional). Two call shapes
    are attempted: the documented (record, deprecated_symbols=...) and a
    positional-only fallback for pre-signature package versions; any
    exception from both counts as one failure.
    """
    if not (HAS_FRESHNESS_AUDITOR and revise_python_record is not None):
        return None, [], False
    original_code = record.get("full_code")
    calls: List[Callable[Any]] = [
        lambda: revise_python_record(dict(record), deprecated_symbols=DEPRECATED_SYMBOLS),
        lambda: revise_python_record(dict(record)),
    ]
    for call in calls:
        try:
            result = call()
        except Exception:
            continue
        coerced = _coerce_external_revision_result(result, original_code)
        if coerced is None:
            return None, [], False
        return coerced[0], coerced[1], False
    return None, [], True


def _read_jsonl_strict(path: Path) -> Tuple[List[Dict[str, Any]], List[str]]:
    """
    Line-level-aware JSONL read for the R-6 .corrupt hygiene pass.
    Returns (records, torn_lines): torn = non-blank lines that are not
    valid JSON objects. Differs from _read_jsonl in two deliberate ways:
    torn lines are REPORTED (not silently skipped) and the read uses
    errors="replace" so an undecodable/externally corrupted file yields
    torn lines instead of killing the pass.
    """
    records: List[Dict[str, Any]] = []
    torn: List[str] = []
    if not path.exists():
        return records, torn
    # R-16 (L-5 pairing): newline-exact split — same model as _read_jsonl;
    # a raw U+2028 inside a record line is one character, not a boundary.
    for line in re.split(r"\r\n|\r|\n", path.read_text(encoding="utf-8", errors="replace")):
        stripped = line.strip()
        if not stripped:
            continue
        try:
            rec = json.loads(stripped)
        except json.JSONDecodeError:
            torn.append(line)
            continue
        if isinstance(rec, dict):
            records.append(rec)
        else:
            torn.append(line)
    return records, torn


def _atomic_write_lines(path: Path, lines: List[str]) -> None:
    """
    Durable atomic plain-text line write (.corrupt hygiene target file):
    the same temp + flush + fsync + os.replace discipline as
    _atomic_write_jsonl, for raw non-JSON lines preserved verbatim.
    """
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_name(path.name + ".tmp")
    with open(tmp, "w", encoding="utf-8") as fh:
        for line in lines:
            fh.write(line.rstrip("\n") + "\n")
        fh.flush()
        os.fsync(fh.fileno())
    os.replace(tmp, path)


def _quarantine_torn_lines(path: Path, torn_lines: List[str]) -> str:
    """
    Moves one staging file's torn lines to <name>.corrupt: ordered-dedup
    merge with any existing .corrupt content, written atomically BEFORE
    the caller rewrites the staging file without them — a crash between
    the two writes can duplicate nothing (the merge is deduped by line
    text, so a re-detecting pass appends nothing). Returns the warning
    text for the caller's staging_warnings channel (R-9 surface).
    """
    corrupt_path = path.with_name(path.name + ".corrupt")
    existing: List[str] = []
    if corrupt_path.exists():
        # R-16 (L-5 pairing): newline-exact split, same model as the
        # record readers — a preserved torn line containing a raw
        # U+2028 stays ONE line here instead of being shredded.
        existing = [
            line
            for line in re.split(
                r"\r\n|\r|\n", corrupt_path.read_text(encoding="utf-8", errors="replace")
            )
            if line.strip()
        ]
    merged: List[str] = []
    seen: set = set()
    for line in existing + [line for line in torn_lines if line.strip()]:
        key = line.strip()
        if key in seen:
            continue
        seen.add(key)
        merged.append(line)
    _atomic_write_lines(corrupt_path, merged)
    return (
        f"moved {len(torn_lines)} corrupt line(s) to {corrupt_path.name}"
        f" (line-level tear, .corrupt hygiene): {path.name}"
    )


def _load_row_payload(raw: Any) -> Dict[str, Any]:
    """Tolerant schema_json parse for re-recording (torn -> {})."""
    if isinstance(raw, str) and raw.strip():
        try:
            loaded = json.loads(raw)
        except json.JSONDecodeError:
            return {}
        return loaded if isinstance(loaded, dict) else {}
    return {}


def _stamp_revision_attempt(rec: Dict[str, Any], rule_ids: List[str], stamp: str) -> Dict[str, Any]:
    """
    The bounded still-stale marker (R-6): overwritten every pass, never
    accumulated — {"at": pass timestamp, "rules": what the pass tried}.
    The record's original audit_failures (its quarantine reason) are
    deliberately kept as-is.
    """
    rec["revision_attempted"] = {"at": stamp, "rules": sorted(rule_ids)}
    return rec


def _stamp_revision_withheld(
    rec: Dict[str, Any], reason: str, stamp: str
) -> Dict[str, Any]:
    """
    Iter-3 audit (F2b): the bounded WITHHELD marker for a queued record
    whose own acquisition evidence does not qualify it for reintegration.
    The record stays in the quarantine queue (never claimed, never
    staged, never exported) with the review reason attached; overwritten
    every pass like the revision_attempted marker.
    """
    rec["revision_withheld"] = {"at": stamp, "reason": reason}
    return rec


def _revised_candidate_record(
    rec: Dict[str, Any], revised_code: str, rule_ids: List[str], stamp: str
) -> Dict[str, Any]:
    """
    The reintegrating record: dataset provenance fields are KEPT
    (source_dataset, sha — the origin revision), harvested_at is
    refreshed to the staging-write time, the stale audit_failures are
    dropped (the candidate is re-audited FRESH), and revision_log
    documents the revision (rules + timestamp + origin, bounded).
    """
    candidate = {
        key: value
        for key, value in rec.items()
        if key not in ("audit_failures", "revision_attempted")
    }
    candidate["full_code"] = revised_code
    candidate["harvested_at"] = stamp
    candidate["revision_log"] = {
        "rules": sorted(rule_ids),
        "revised_at": stamp,
        "source_dataset": str(rec.get("source_dataset") or "unknown"),
        "source_sha": _dataset_sha_key(rec.get("sha")),
    }
    return candidate


def revise_category(category: str, global_cfg: Dict[str, Any], state_db: HarvesterStateDB) -> Dict[str, Any]:
    """
    R-6 (H-2): drains one category's quarantine work queue (see the
    section block comment above for the full semantics). Offline: no
    Hub client, no LLM, no dataset streams. Returns the per-category
    revise summary that run()'s manifest surfaces:

      revised_records      records reintegrated into the corpus this
                           pass (newly staged — duplicates of content
                           already owned are counted by
                           duplicates_skipped instead, mirroring the
                           harvest loop's new-rows semantics)
      revision_failed      records still stale after the codemod pass —
                           they keep their queue slot, restamped with a
                           bounded revision_attempted marker
      withheld_unqualified records kept OUT of the corpus because their
                           own acquisition evidence does not qualify them
                           (iter-3 audit F2b: missing/unpinned/mismatched
                           quarantine evidence, or a corpus binding that
                           no longer holds) — they keep their queue slot
                           with a bounded revision_withheld marker
      quarantine_remaining records left in quarantine staging after the
                           drain (the materialized quarantine.jsonl is
                           rebuilt from exactly this remainder)
      duplicates_skipped / cross_category_duplicates / staging_warnings
                           reused R-4/R-9 counters and the R-9 warning
                           channel (.corrupt hygiene events, external
                           revisor failures)

    Idempotent by construction on a drained queue: no quarantine files
    -> no processing, no staging writes, no DB re-recordings, and the
    compaction at the end is a no-diff rewrite.
    """
    out_dir = Path(global_cfg["output_dir"]) / category
    out_dir.mkdir(parents=True, exist_ok=True)
    holdout_ratio = global_cfg["eval_holdout_ratio"]
    revise_stamp = datetime.now(timezone.utc).isoformat()

    summary: Dict[str, Any] = {
        "category": category,
        "revised_records": 0,
        "revision_failed": 0,
        "withheld_unqualified": 0,
        "quarantine_remaining": 0,
        "duplicates_skipped": 0,
        "cross_category_duplicates": 0,
        "staging_warnings": [],
    }

    # Queue hygiene mirrors harvest_category's start-of-category pass:
    # legacy one-shot migration (a legacy quarantine.jsonl IS queue
    # content), then reconcile (orphan re-homes, superseded-slot drops,
    # unattributable-file warnings), then the R-16 crash-torn .tmp
    # sweep. No start-of-pass compaction: the end-of-pass compaction
    # below is the single materialization.
    _migrate_legacy_tree(out_dir, category, state_db)
    summary["staging_warnings"] = _reconcile_staging_versions(out_dir, category, state_db)
    summary["staging_warnings"].extend(_sweep_crash_tmp_files(out_dir))

    # .corrupt hygiene over the corpus staging set (R-6, R-9 channel):
    # torn lines are moved to .corrupt and the file rewritten without
    # them, one staging_warnings entry per file. (R-16: this scan no
    # longer accumulates per-dataset present-in-corpus counts — the
    # reintegration re-recordings now recount from the POST-STAGING
    # corpus set (pass 2b below), which stays correct under the
    # crash-retry window; the pass-start scan kept a per-FILE dedup
    # that double-saw the same content across files.)
    for path in _corpus_staging_files(out_dir):
        records, torn = _read_jsonl_strict(path)
        if torn:
            summary["staging_warnings"].append(_quarantine_torn_lines(path, torn))
            _atomic_write_jsonl(path, records)

    # ---- pass 1 (classification, in memory): every queue file --------
    external_failures = 0
    handled_shas: set = set()
    per_ds_new: Dict[str, int] = {}
    per_ds_dup_drained: Dict[str, int] = {}
    per_ds_remainders: Dict[str, int] = {}
    pending: Dict[Tuple[str, Optional[str]], List[Dict[str, Any]]] = {}
    drains: List[Tuple[Path, List[Dict[str, Any]]]] = []

    # Iter-3 audit (F2b): the acquisition-evidence gate for revision,
    # cached per (dataset, revision). A queued record may enter the
    # exportable corpus only when (i) the corpus staging it would merge
    # into still matches its own recorded binding (no certifying a stale
    # or interrupted update) and (ii) the record's OWN source input —
    # the quarantine attempt that produced it — carries verified pinned
    # acquisition evidence matching the corpus contribution's stream.
    eligibility: Dict[Tuple[str, str], Optional[str]] = {}

    def _withhold_reason(ds_id: str, raw_sha: Any) -> Optional[str]:
        key = (ds_id, _dataset_sha_key(raw_sha))
        if key not in eligibility:
            corpus_evidence = _read_staging_provenance(out_dir, ds_id, raw_sha)
            quarantine_evidence = _read_quarantine_provenance(out_dir, ds_id, raw_sha)
            recorded = (
                corpus_evidence.get("records_staged")
                if isinstance(corpus_evidence, dict) else 0
            )
            retained = (
                isinstance(recorded, int)
                and not isinstance(recorded, bool)
                and recorded > 0
            )
            if retained and not _staging_binding_holds(out_dir, ds_id, raw_sha):
                # A retained (nonzero) contribution whose bytes no longer
                # match its own binding is a stale or interrupted update:
                # the revision pass must not adopt it as freshly bound.
                reason: Optional[str] = "corpus_binding_stale"
            elif not _quarantine_binding_holds(out_dir, ds_id, raw_sha):
                reason = "quarantine_binding_stale"
            else:
                reason = _revision_inheritance_reason(
                    corpus_evidence, quarantine_evidence
                )
            eligibility[key] = reason
        return eligibility[key]

    for path in _quarantine_staging_files(out_dir):
        records, torn = _read_jsonl_strict(path)
        had_torn = bool(torn)
        if torn:
            summary["staging_warnings"].append(_quarantine_torn_lines(path, torn))
        remainders: List[Dict[str, Any]] = []
        drained_any = False
        for rec in records:
            ds_id = str(rec.get("source_dataset") or "unknown")
            code = rec.get("full_code")
            original_code = code if isinstance(code, str) else ""

            # Iter-3 audit (F2b): withhold BEFORE any claim or staging
            # change when the record's own acquisition evidence does not
            # qualify it to inherit the corpus contribution's release
            # eligibility (missing/unpinned/mismatched quarantine
            # evidence, or a corpus binding that no longer holds).
            withhold = _withhold_reason(ds_id, rec.get("sha"))
            if withhold is not None:
                remainders.append(_stamp_revision_withheld(rec, withhold, revise_stamp))
                summary["withheld_unqualified"] += 1
                continue

            revised_code: Optional[str] = None
            rule_ids: List[str] = []
            used_external = False
            if HAS_FRESHNESS_AUDITOR and revise_python_record is not None:
                ext_code, ext_rules, ext_failed = _external_revise_full_code(rec)
                if ext_failed:
                    # Hook bug, not a verdict: degrade loudly (counted
                    # below) to the built-in codemod for this record.
                    external_failures += 1
                else:
                    used_external = True
                    revised_code, rule_ids = ext_code, ext_rules
            if not used_external:
                revised_code, rule_ids = _rewrite_deprecated_code(original_code)

            if not rule_ids or revised_code is None or revised_code == original_code:
                # Nothing applied, or the external revisor confirmed no
                # revision: keep the queue slot with the marker.
                remainders.append(_stamp_revision_attempt(rec, rule_ids, revise_stamp))
                summary["revision_failed"] += 1
                continue

            candidate = _revised_candidate_record(rec, revised_code, rule_ids, revise_stamp)
            is_fresh, _reasons = check_freshness(candidate, category)
            if not is_fresh:
                # The rewrite was not sufficient (e.g. a SyntaxError
                # record the token codemod could still touch): the
                # ORIGINAL keeps its slot; the marker records the
                # attempt's rules.
                remainders.append(_stamp_revision_attempt(rec, rule_ids, revise_stamp))
                summary["revision_failed"] += 1
                continue

            content_sha = _content_sha256(candidate["full_code"])
            if content_sha in handled_shas or state_db.lookup_category_occurrence(
                content_sha, category
            ) is not None:
                # Modern form already owned in this category: the stale
                # form's purpose is served — drain without a corpus row.
                summary["duplicates_skipped"] += 1
                per_ds_dup_drained[ds_id] = per_ds_dup_drained.get(ds_id, 0) + 1
                drained_any = True
                continue

            # Fresh write — the normal R-4 claim path, no special cases.
            claim = state_db.lookup_content(content_sha)
            if claim is not None:
                # Globally owned: the stored split wins (materialization
                # reads it back from content_index); only the cross-
                # category accounting differs.
                if claim["first_category"] != category:
                    summary["cross_category_duplicates"] += 1
            else:
                split = "eval" if is_eval_holdout(candidate, holdout_ratio) else "train"
                state_db.claim_content(content_sha, split, ds_id, category)
            handled_shas.add(content_sha)
            pending.setdefault((ds_id, rec.get("sha")), []).append(candidate)
            summary["revised_records"] += 1
            per_ds_new[ds_id] = per_ds_new.get(ds_id, 0) + 1
            drained_any = True

        if remainders:
            drains.append((path, remainders))
            summary["quarantine_remaining"] += len(remainders)
            for rec in remainders:
                ds_id = str(rec.get("source_dataset") or "unknown")
                per_ds_remainders[ds_id] = per_ds_remainders.get(ds_id, 0) + 1
        elif drained_any or had_torn:
            # Drained queue slot (or an all-torn file whose raw lines
            # are preserved in .corrupt): the slot itself is removed —
            # an empty quarantine file would only feed unattributable
            # warnings on every later reconcile.
            drains.append((path, []))

    if external_failures:
        summary["staging_warnings"].append(
            f"external revise hook failed on {external_failures} record(s);"
            " built-in codemods used"
        )

    # ---- pass 2 (durable, R-2 ordering): stage BEFORE draining -------
    # Iter-3 audit (F2b): the pre-merge binding snapshot per key is what
    # the refresh below is allowed to re-bind from — captured from the
    # file the pass-1 guard validated.
    prior_staging: Dict[Tuple[str, Optional[str]], Tuple[int, Optional[str]]] = {}
    for (ds_id, raw_sha), recs in pending.items():
        dest = _corpus_staging_path(out_dir, ds_id, raw_sha)
        prior_staging[(ds_id, raw_sha)] = (
            (len(_read_jsonl(dest)), _file_sha256(dest)) if dest.exists() else (0, None)
        )
        existing = {_record_content_sha(r): r for r in _read_jsonl(dest)}
        merged = list(existing.values())
        for rec in recs:
            content_sha = _record_content_sha(rec)
            if content_sha is None or content_sha in existing:
                continue
            merged.append(rec)
            existing[content_sha] = rec
        _atomic_write_jsonl(dest, merged)
    for (ds_id, _raw_sha), recs in pending.items():
        for rec in recs:
            content_sha = _record_content_sha(rec)
            if content_sha is not None:
                state_db.claim_category_occurrence(content_sha, category, ds_id)
    # Iter-2 audit (F2): the merges above changed the staging bytes —
    # each touched sidecar's content binding must track the merged file
    # or the export gate would flag the pair as a mismatched partial
    # update. Iter-3 (F2b): the refresh is additionally gated on the
    # captured pre-merge snapshot — a stale or interrupted staging update
    # is never certified fresh by a revision pass.
    for key, _recs in pending.items():
        _refresh_staging_provenance_binding(
            out_dir, key[0], key[1], prior_staging=prior_staging.get(key)
        )

    # ---- pass 2b (R-16, carried R-6(a)/R-15(a)): the present-in-corpus
    # recount. Replaces the pre-fix records_saved arithmetic
    # (pass-start corpus_counts + per-dataset new_count), which
    # double-saw on two edges: (i) a crash between staging and claim
    # leaves the revised content in corpus staging when the retry's
    # pass-start scan counts it, and the re-revised candidate counts it
    # AGAIN (records_saved == 2 while staging holds one record); (ii)
    # the per-FILE `seen` dedup in the pass-start scan double-counted
    # the same content sha across two staging files (the cross-file
    # +1 edge) while compaction materializes it once. The recount is
    # taken AFTER pass-2 staging and mirrors compaction's exact rule
    # (sorted files, GLOBAL first-seen dedup, content attributed to
    # the first file's dataset), so records_saved equals what the next
    # compaction will actually materialize for that dataset — by
    # construction, on every crash/retry interleaving. The pass-2
    # merge guard itself is unchanged (a candidate already in the
    # destination file is still skipped, never re-appended).
    present_counts: Dict[str, int] = {}
    globally_seen: set = set()
    for path in _corpus_staging_files(out_dir):
        for rec in _read_jsonl(path):
            content_sha = _record_content_sha(rec)
            if content_sha is None or content_sha in globally_seen:
                continue
            globally_seen.add(content_sha)
            present_ds = str(rec.get("source_dataset") or "unknown")
            present_counts[present_ds] = present_counts.get(present_ds, 0) + 1

    # Reintegration re-recordings (see the taxonomy block note): only
    # datasets this pass actually drained something for, only rows in
    # the completed-row-loop family, never HARVESTED with a zero count.
    for ds_id in sorted(set(per_ds_new) | set(per_ds_dup_drained)):
        row = state_db.dataset_row(ds_id, category)
        if row is None:
            continue
        status_base = str(row.get("status") or "").split(":", 1)[0].strip()
        if status_base not in _REINTEGRATION_ROW_STATUSES:
            continue
        new_count = per_ds_new.get(ds_id, 0)
        records_saved = present_counts.get(ds_id, 0)
        if records_saved <= 0:
            # All revisions were duplicate drains of content other
            # datasets own: the dataset's corpus contribution is still
            # zero, so its zero-yield-family status stays truthful.
            continue
        quarantined = per_ds_remainders.get(ds_id, 0)
        payload = {
            **_load_row_payload(row.get("schema_json")),
            "revised_records": new_count,
            "quarantine_remaining": quarantined,
        }
        # R-16 (carried R-6 audit (a)/R-12 audit (e)): a HARVESTED
        # re-record with records_saved > 0 CLEARS the purge-event flag
        # — the dataset's corpus contribution is no longer zero, so
        # the stale flag from an earlier version-bump purge must not
        # survive into the new recording. rows_scanned / truncated
        # deliberately PERSIST (no blanket-clear): they describe the
        # dataset's last HARVEST scan and remain true regardless of the
        # revision; only the zero-contribution claim is invalidated by
        # reintegration. The distinction is transcribed into the
        # manifest's scan_semantics note.
        payload.pop("version_bump_purged_to_zero", None)
        state_db.record_result(
            ds_id,
            category,
            row["rank_source"],
            row["sha"],
            row["last_modified"],
            "HARVESTED",
            records_saved=records_saved,
            quarantined=quarantined,
            schema_map=payload,
            license=row.get("license"),
        )

    # ---- the drain itself, then the materialization ------------------
    for path, remainders in drains:
        if remainders:
            # Iter-4 audit (F2b): verify the PRE-drain queue against its
            # own sidecar BEFORE rewriting it. Only a verified binding may
            # be refreshed to describe the remainders; a stale or missing
            # binding keeps the prior sidecar UNCHANGED, so the mismatch —
            # and the withhold — survives across retries and replacement
            # bytes can never re-acquire the prior attempt's pin evidence.
            # The drain's diagnostic is stored separately, on the queued
            # record itself (_stamp_revision_withheld), not in the sidecar.
            binding_held = _sidecar_binding_holds(
                path, _read_provenance_file(_quarantine_sidecar_for(path))
            )
            _atomic_write_jsonl(path, remainders)
            if binding_held:
                # Iter-3 audit (F2b): the drain rewrote a VERIFIED queue
                # slot — the quarantine sidecar's count/hash must describe
                # the remainders so the next pass's inheritance gate reads
                # truthful evidence.
                _refresh_quarantine_binding(path, remainders)
        else:
            path.unlink()
            _quarantine_sidecar_for(path).unlink(missing_ok=True)

    _compact_category(out_dir, category, state_db, holdout_ratio)
    return summary


# ---------------------------------------------------------------------------
# R-8 (H-4): license capture & allowlist gate.
#
# Discovery enrichment: expand=["cardData", ...] is the ONLY supported way
# to obtain licenses from list_datasets on hub 1.x. Live-verified on the
# installed hub 1.33.0 (2026-11-27): the task row's literal
# expand=["license"] is a server-side 400 ("Invalid option: expected one
# of ... cardData ..."), and default expand-less list responses return
# card_data=None. cardData is therefore requested TOGETHER WITH the
# properties the harvester already consumes (gated / lastModified / sha),
# because the Hub returns ONLY the listed properties when expand is used —
# requesting cardData alone would silently break gated filtering and
# version tracking.
#
# Compatibility (fenced-mock contract): the enriched call is attempted
# first and falls back on TypeError — raised by every test double (the
# fenced MockHfApi signature has no expand kwarg) and by pre-expand hub
# versions (the requirements floor 0.23.0 predates the kwarg) — to the
# plain unenriched call. Such datasets carry no license and flow through
# the missing-license policy below. The 0.23.0 dual range is DELIBERATE
# (R-16 ruling, documented in pyproject.toml's decision block: the
# fallback machinery and both sort-key spellings are test-pinned; the
# new <2.0.0 ceiling bounds the covered contract).
#
# Matching: fnmatch patterns, case-insensitive (both sides lowercased;
# fnmatchcase avoids the platform-dependent normcase of fnmatch.fnmatch).
# A multi-license dataset (card `license: [a, b]`, joined "a | b") passes
# only when EVERY listed license matches — a dataset partly under a
# disallowed license is blocked. Config validation (R-9, full schema
# since R-11) type/value-checks both license keys when present; the pair
# is DEFAULT-BOTH (unified by R-11): missing keys fall back to the
# module defaults below, which are the single default source (the
# shipped categories.yaml mirrors them — pinned equal by tests).
# ---------------------------------------------------------------------------

# Default allowlist, narrowed by owner ruling (2026-11-27, recorded in
# qa_qc/cycle_log.md): the blanket "cc-by*" pattern is replaced with
# explicit cc-by / cc-by-sa patterns, so NC/ND variants (cc-by-nc-*,
# cc-by-nd-*, and combinations like cc-by-nc-sa-*) are deliberately NOT
# matched -> LICENSE_BLOCKED out of the box. Attribution (cc-by) and
# share-alike (cc-by-sa) are accepted. Unlisted versions such as
# cc-by-2.0 do not match either (deliberate strictness — add them here
# or in categories.yaml only if the deployment's compliance posture
# allows). "other" and "public-domain" cover the Hub's generic tags for
# unclassified/public content.
DEFAULT_LICENSE_ALLOWLIST = (
    "mit",
    "apache-2.0",
    "bsd-*",
    "cc-by",
    "cc-by-3.0",
    "cc-by-4.0",
    "cc-by-sa",
    "cc-by-sa-*",
    "cc0-*",
    "public-domain",
    "unlicense",
    "other",
)
DEFAULT_LICENSE_MISSING_POLICY = "allow"
# "cardData" carries the license (DatasetCardData.license on hub 1.x); the
# other three keep the discovery contract intact under expand. "tags"
# (HANDOFF-1, measured 2026-12-08) restores the metadata the Hub otherwise
# blanks: when cardData is expanded the Hub answers tags: None, so every
# discovered candidate arrived with no modality/task/size/language and
# discovery could not see what a dataset is. A hub that rejects the option
# degrades exactly as before — _is_expand_fallback_exception retries the
# plain call on TypeError / HTTP-400 (semantics unchanged).
_LICENSE_EXPAND_PROPERTIES = ("cardData", "gated", "lastModified", "sha", "tags")
# Storage cap for one canonical license string (cards are untrusted YAML).
_LICENSE_MAX_CHARS = 500


def _normalize_license_value(value: Any) -> Optional[str]:
    """
    Canonical one-line license string from an untrusted card value:
    str -> trimmed; list/tuple -> non-empty string entries joined with
    " | " (None entries skipped); other truthy values -> str(). None /
    empty -> None. Capped at _LICENSE_MAX_CHARS.
    """
    if value is None:
        return None
    if isinstance(value, str):
        text = value.strip()
    elif isinstance(value, (list, tuple)):
        parts: List[str] = []
        for item in value:
            if item is None:
                continue
            item_text = str(item).strip()
            if item_text:
                parts.append(item_text)
        text = " | ".join(parts)
    else:
        text = str(value).strip()
    if not text:
        return None
    return text[:_LICENSE_MAX_CHARS]


def _extract_dataset_license(ds_info: Any) -> Optional[str]:
    """
    R-8 (H-4): best-effort upstream license for a discovery-listed dataset,
    or None when none is published/available. Never raises.

    Read defensively, in order: a direct `license` attribute first (future
    hub versions / test doubles), then `card_data` — on hub 1.x a
    DatasetCardData object exposing `.license` (str | list | None); a
    plain mapping is also accepted for duck-typed doubles. An unreadable
    card degrades to None; the license_missing_policy then decides.
    """
    direct = _normalize_license_value(getattr(ds_info, "license", None))
    if direct is not None:
        return direct
    card_data = getattr(ds_info, "card_data", None)
    if card_data is None:
        return None
    if isinstance(card_data, dict):
        return _normalize_license_value(card_data.get("license"))
    return _normalize_license_value(getattr(card_data, "license", None))


def _license_allowed(license_value: str, allowlist: List[str]) -> bool:
    """
    True when EVERY listed license of `license_value` matches at least one
    fnmatch pattern in `allowlist`, case-insensitively. Multi-license
    values use the " | " join produced by _normalize_license_value.
    """
    parts = [part for part in (seg.strip() for seg in license_value.split("|")) if part]
    if not parts:
        return False
    lowered_patterns = [pattern.strip().lower() for pattern in allowlist]
    return all(
        any(fnmatch.fnmatchcase(part.lower(), pattern) for pattern in lowered_patterns)
        for part in parts
    )


def _license_allowlist_from_config(raw: Any) -> List[str]:
    """
    Coerces the `license_allowlist` config value into a pattern list.
    A single string is one pattern; missing/non-collection values fall
    back to DEFAULT_LICENSE_ALLOWLIST, as does an explicitly empty result
    (fail-open, consistent with the corrupt-timer policy — the R-9
    validator, full schema since R-11, rejects an explicitly-empty
    allowlist loudly on the run() path; this fallback covers direct
    harvest_category callers that skip validation).
    """
    if isinstance(raw, str):
        patterns = [raw]
    elif isinstance(raw, (list, tuple)):
        patterns = [str(item).strip() for item in raw]
    else:
        patterns = list(DEFAULT_LICENSE_ALLOWLIST)
    cleaned = [pattern for pattern in patterns if pattern]
    return cleaned or list(DEFAULT_LICENSE_ALLOWLIST)


def _is_expand_fallback_exception(exc: BaseException) -> bool:
    """
    R-12 (carried R-8 audit): True when a failed ENRICHED list_datasets
    call should be retried WITHOUT expand (the plain pre-R-8 call).

    Retryable CONTRACT failures only — everything else must PROPAGATE so
    the R-12 discovery-error machinery (M-3) records it instead of a
    retry masking the real cause:
      - TypeError: every test double and pre-expand hub version (the
        binding-level "no expand kwarg" signature) — the pre-R-12
        fallback contract, unchanged.
      - BadRequestError: hub 1.x raises it for the server-side HTTP-400
        the Hub answers to an unsupported expand option (live-verified
        2026-11-27 on hub 1.33.0, see the import guard above).
      - duck-typed 400: any exception exposing the failed response's
        status_code (HfHubHTTPError.response.status_code on hub lines
        lacking the dedicated class), or a bare .status_code — so test
        doubles and future hub variants express the same contract.
    A 429/401/5xx/network error is NOT retryable here: it is orthogonal
    to expand (the plain call would fail identically), so it propagates
    to fetch_top_datasets' per-source error capture below.
    """
    if isinstance(exc, TypeError):
        return True
    if _HubBadRequestError is not None and isinstance(exc, _HubBadRequestError):
        return True
    response = getattr(exc, "response", None)
    if getattr(response, "status_code", None) == 400:
        return True
    return getattr(exc, "status_code", None) == 400


def _list_datasets_enriched(api: Any, search_query: str, sort_key: str, limit: int) -> Any:
    """
    list_datasets with license enrichment (expand=["cardData", ...]).

    R-12 (carried R-8 audit): falls back to the plain unenriched call
    when the enriched call fails with a CONTRACT error — TypeError (the
    signature every test double and pre-expand hub version presents) or
    the HTTP-400 the Hub answers to an unsupported expand option
    (BadRequestError on hub 1.x; see _is_expand_fallback_exception) — so
    discovery never breaks when the kwarg/option is unsupported; those
    datasets simply carry no license (license_missing_policy then
    applies). Any OTHER exception (network, auth, 429) propagates to the
    caller's per-rank-source handling (R-12 discovery-errors), never
    swallowed here: a non-TypeError expand failure previously fell into
    the M-3 silent-swallow class.
    """
    try:
        return api.list_datasets(
            search=search_query,
            sort=sort_key,
            limit=limit,
            expand=list(_LICENSE_EXPAND_PROPERTIES),
        )
    except Exception as exc:
        if _is_expand_fallback_exception(exc):
            return api.list_datasets(search=search_query, sort=sort_key, limit=limit)
        raise


# R-12 (M-3): the three rank sources every category's discovery
# attempts, in priority order. harvest_category's loud-abort check keys
# off this exact set ("all rank sources failed" == every source below
# recorded a discovery error).
RANK_SOURCES = ("downloads", "likes", "trending_score")

# R-12 (M-3): bounded one-line description of a discovery-source
# exception (M-6 discipline: str(exc) of a network/HTTP error can embed
# URLs, local paths and long server bodies, and no unbounded exception
# text may reach a summary, manifest, or status column). The 120-char
# cap leaves room for the source name and the all-sources-failed error
# line inside run()'s 500-char manifest bound even when all three
# sources fail.
_DISCOVERY_ERROR_MAX_CHARS = 120


def _sanitize_single_line(text: str, max_chars: int) -> str:
    """
    R-16 (carried R-12 audit (b)): one bounded, NEWLINE-FREE line from
    untrusted exception text. Crafted server bodies and hostile row
    content can embed \r/\\n into str(exc); printed verbatim, those
    bytes would fake additional console lines (including fake
    "Completed '<category>'" lines) or inject blank lines into a
    summary list. Runs of CR/LF collapse to " / "; the result is then
    truncated to max_chars. Applied to EVERY exception text that can
    reach the console, a summary, or the manifest: discovery-error
    entries and run()'s per-category FAILED lines (the manifest
    re-embeds the same sanitized string — json.dumps would escape a
    newline safely, but keeping one canonical form means the console
    and the manifest never disagree).
    """
    return re.sub(r"[\r\n]+", " / ", text)[:max_chars]


def _describe_exception(
    exc: BaseException, max_chars: int = _DISCOVERY_ERROR_MAX_CHARS
) -> str:
    """Bounded "<ExcType>: <message>" description, truncated to max_chars."""
    return _sanitize_single_line(f"{type(exc).__name__}: {exc}", max_chars)


def _run_jobs(jobs: List[Callable[[], Any]], workers: int) -> List[Any]:
    """
    R-14 (Opt-5): execute zero-argument callables — INLINE on the calling
    (coordinator) thread when workers <= 1, else on a bounded
    ThreadPoolExecutor. Results are returned in SUBMISSION order
    regardless of completion order, so callers that consume results by
    position stay deterministic under parallelism.

    Every job must be a self-contained unit that cannot raise (job
    builders convert their internal exceptions into result values).
    Boundedness, stated honestly: the LLM jobs carry urlopen's
    PER-SOCKET-OPERATION timeout (GEMMA_TIMEOUT_SECONDS / --timeout) —
    every connect and every individual read is bounded by that value,
    so a STALLED endpoint (sends nothing) errors at the bound instead
    of hanging the call, exactly the pre-R-14 behaviour. That is NOT a
    wall-clock deadline on the whole call: an endpoint that keeps
    trickling bytes (each chunk within the bound) keeps one call — and
    with it one future — open for up to timeout x (number of socket
    operations the endpoint takes), unbounded by design against a
    pathological trickle server; the preview jobs likewise inherit the
    loader's transport semantics exactly as the serial baseline did.
    Consequence for the join below: shutdown(wait=True) is NOT
    guaranteed to return within any fixed multiple of the timeout, but
    it cannot DEADLOCK — no worker ever waits on a lock or on another
    worker, each is always inside a socket operation that either
    completes, errors at its bound, or ends when the endpoint's
    response ends, so each future completes as soon as its HTTP
    transaction does and the join then returns; only an adversarial
    never-ending trickle (an unbounded wait on progressing I/O, not a
    deadlock — the same exposure the serial baseline had on this same
    urlopen site) can stall it indefinitely. No future-level
    abandonment / total deadline is used (deliberately: abandoning an
    in-flight call would leave a worker thread running past the
    harvest call — violating the pool-lifetime hygiene carried from
    R-15 — while discarding work whose transport was still making
    per-operation progress).

    workers <= 1 deliberately executes inline with NO pool at all: the
    resolved-to-1 path (what the seam holds before any run() rewrites
    it, and run()'s CLI default) is the exactly-serial baseline —
    identical thread behavior for every caller ON it and every test
    double written against the pre-R-14 world, and no executor object
    that could outlive a test's teardown. (A caller is on this path
    because it RESOLVED to 1 — explicit argument or an untouched seam;
    a direct caller that sticky-inherited a larger run() value is on
    the pool path above, not here.)
    """
    if not jobs:
        return []
    if workers <= 1:
        return [job() for job in jobs]
    with ThreadPoolExecutor(max_workers=workers) as pool:
        futures = [pool.submit(job) for job in jobs]
        return [future.result() for future in futures]


def _fetch_rank_source(
    api: Any, search_query: str, sort_key: str, limit: int
) -> Tuple[Optional[List[Any]], Optional[BaseException]]:
    """
    R-14: ONE rank source's listing as a self-contained job — the unit
    of parallel discovery. Pure with respect to shared state: touches
    only its arguments, records nothing, mutates nothing (the caller owns
    error capture AND the dedup merge, both in RANK_SOURCES order).

    Semantics identical to the pre-R-14 inline loop body, including the
    trending source's 0.x camelCase retry: when both the snake_case and
    camelCase attempts fail, the PRIMARY (snake_case) attempt's exception
    is the returned, diagnostic one (both attempts share one transport);
    a camelCase success is a success with no error, exactly as before.
    """
    try:
        return list(_list_datasets_enriched(api, search_query, sort_key, limit)), None
    except Exception as exc:
        if sort_key == "trending_score":
            try:
                return list(_list_datasets_enriched(api, search_query, "trendingScore", limit)), None
            except Exception:
                return None, exc
        return None, exc


def fetch_top_datasets(
    api: Any,
    search_query: str,
    top_k: int,
    errors_out: Optional[Dict[str, str]] = None,
    workers: Optional[int] = None,
) -> List[Tuple[str, Any]]:
    """
    Fetches top_k datasets by downloads, likes, and trending_score in order,
    skipping duplicates and gated repos within the discovery pass.

    R-8: each rank source is requested through _list_datasets_enriched so
    the returned DatasetInfo objects carry cardData (license) where the
    installed hub version supports it; unsupported expand signatures
    degrade transparently to the plain call.

    R-12 (M-3): a rank source whose listing RAISES (auth failure, 429,
    network error, an expand contract error the plain retry also hits)
    is recorded into errors_out[sort_key] as a bounded "<Type>: <message>"
    string instead of the pre-R-12 silent `except Exception: continue` —
    an auth failure previously degraded a whole category to "zero
    candidates" with an all-zeros summary and no warning. A source that
    answers with ZERO results is NOT an error and records nothing, so
    success-with-zero stays distinguishable from failure. errors_out is
    optional and purely observational: omitted (or None), the call
    behaves exactly as before. For the trending source, the 0.x
    camelCase retry's failure is folded into the same entry: both
    attempts share one transport, so the PRIMARY (snake_case) attempt's
    exception is the recorded, diagnostic one.

    R-14 (Opt-5): the three rank sources may run CONCURRENTLY — a
    bounded pool when the resolved `workers` > 1, inline one-source-at-
    a-time otherwise. Two determinism guarantees make the parallel path
    byte-identical to the serial baseline:
      - MERGE ORDER IS SOURCE ORDER, never completion order: per-source
        results are collected by position and the dedup/gated merge
        below walks RANK_SOURCES in its fixed priority order, so the
        candidate list — and every downstream order-sensitive consumer
        (row loops, content-claim attribution, manifest entries) — is
        identical no matter which source answered first.
      - ERROR ORDER IS SOURCE ORDER too: errors_out is written by the
        COORDINATOR after every source answered, in RANK_SOURCES order,
        so the category summary's discovery_errors list keeps its
        stable downloads/likes/trending_score ordering under
        parallelism.
    The `workers` parameter resolves through RUN_PARALLEL_SETTINGS when
    omitted (None). STICKY INHERITANCE (auditor R-14 iter-3 RC2): that
    seam is initialised to the exactly-serial baseline (workers=1) and
    run() is its only writer, rewriting it once per run()-entry — so a
    direct caller that omits `workers` inherits the most recent run()'s
    setting in this process (run(--workers 4) earlier means workers=4
    here until the next run()-entry); pass workers explicitly to be
    independent of run() history. A fresh process, or one where run()
    has not been entered, resolves to the serial baseline.

    R-16 (carried R-14 audit (c), documented decision): a garbage
    resolved workers value here (<= 0 / non-int) SILENTLY degrades to
    the serial path — the `min(resolved, ...) if resolved > 1 else 1`
    clamp in the body — instead of raising. Deliberately NOT hardened
    to a loud ValueError: unlike harvest_category (whose run()-path
    flags are pre-validated loudly at run() entry), this is a leaf
    helper that direct historical callers feed from their own seams;
    the loud run()/harvest_category checks guard every CLI entry, so
    the asymmetry is bounded to a direct caller passing explicit
    garbage — documented rather than hardened (the R-14 audit's
    "validate loudly or document" alternative, decided as document).
    """
    resolved_workers = workers if workers is not None else RUN_PARALLEL_SETTINGS["workers"]
    limit = top_k * 2
    per_source = _run_jobs(
        [
            (lambda sort_key=sort_key: _fetch_rank_source(api, search_query, sort_key, limit))
            for sort_key in RANK_SOURCES
        ],
        min(resolved_workers, len(RANK_SOURCES)) if resolved_workers > 1 else 1,
    )

    seen_ids = set()
    ordered: List[Tuple[str, Any]] = []
    for sort_key, (results, exc) in zip(RANK_SOURCES, per_source):
        if exc is not None:
            if errors_out is not None:
                errors_out[sort_key] = _describe_exception(exc)
            continue
        added_for_sort = 0
        for ds_info in results:
            if ds_info.id in seen_ids or getattr(ds_info, "gated", False):
                continue
            seen_ids.add(ds_info.id)
            ordered.append((sort_key, ds_info))
            added_for_sort += 1
            if added_for_sort >= top_k:
                break

    return ordered


# R-9: stored-status -> summary counter, the single mapping behind
# harvest_category's per-run status counters. Counted from the status
# STORED by record_result (dead-letter escalations therefore surface at
# their terminal status). Statuses absent here (HARVESTED,
# REJECTED_BY_GEMMA, GEMMA_ERROR, LOAD_ERROR, EMPTY_DATASET) keep their
# existing counters (datasets_harvested / datasets_rejected) or are
# visible per dataset via the manifest's per-dataset entries.
_STATUS_SUMMARY_KEYS: Dict[str, str] = {
    "HARVESTED_DUP_ONLY": "datasets_dup_only",
    "SCHEMA_INVALID": "schema_invalid",
    "HARVESTED_EMPTY": "harvested_empty",
    "YIELD_EXHAUSTED": "yield_exhausted",
    "ERROR_EXHAUSTED": "error_exhausted",
    "LICENSE_BLOCKED": "license_blocked",
}


def _close_stream_best_effort(stream: Any) -> None:
    """
    R-12 (M-4): releases a dataset stream at the moment the harvester is
    done with it — called on the PREVIEW stream before the blocking LLM
    call and on the BULK stream after the row loop. Best effort and
    never raises: hub `datasets` IterableDataset exposes .cleanup(),
    file objects and plain generators .close() (the latter arms
    GeneratorExit); an object with no closer (a list, a list-iterator
    test double) is simply dropped for the GC. A closer that itself
    raises (half-torn transport) is swallowed: the caller's next action
    — the LLM call or the outcome recording — must not be held hostage
    by teardown noise.
    """
    for attr in ("cleanup", "close"):
        closer = getattr(stream, attr, None)
        if callable(closer):
            try:
                closer()
            except Exception:
                pass
            return


# ---------------------------------------------------------------------------
# KAGGLE-1: dataset-source provider boundary.
#
# `DatasetSource` is the seam a non-Hub provider (Kaggle in KAGGLE-2; later
# maybe OpenML/Zenodo) implements so the harvest pipeline in harvest_category
# never grows per-provider branches. It covers exactly the three concerns the
# loop already exercises through the HF seams, and nothing more:
#   * discover() — candidates as the same List[Tuple[rank_source, ds_info]]
#     shape fetch_top_datasets returns today;
#   * open_stream() — one dataset's streaming view, returning the same
#     (stream, split_used, config_used) triple as _open_dataset_stream;
#   * extract_license() — the best-effort upstream-license read
#     (_extract_dataset_license's call site moves behind the seam).
#
# There is deliberately NO provider registry and no per-provider dispatch
# inside the pipeline: the caller constructs the source it wants and passes
# it via harvest_category(source=...). A caller that omits `source` gets an
# HuggingFaceSource built from harvest_category's own api/dataset_loader
# arguments (falling back to the module defaults), so every existing direct
# caller and injected seam keeps working unchanged.
#
# Call-time resolution: HuggingFaceSource DELEGATES to the existing module
# functions fetch_top_datasets / _open_dataset_stream / _extract_license and
# falls back to the hf_load_dataset module global inside the method body —
# every name is resolved at call time, never at import, so the suite's
# monkeypatching of gh.hf_load_dataset (and of the helpers themselves)
# keeps working exactly as before (handoff §3.2).
# ---------------------------------------------------------------------------

HF_PROVIDER = "huggingface"


class DatasetSource(Protocol):
    """Structural interface every harvest source implements (KAGGLE-1).

    `provider` is the stable provider id used by qualified_dataset_key and
    carried on each harvest plan item; "huggingface" is reserved for the
    legacy HF identity (raw dataset ids, no namespace prefix).
    """

    provider: str

    def discover(
        self,
        search_query: str,
        top_k: int,
        errors_out: Optional[Dict[str, str]] = None,
        workers: Optional[int] = None,
    ) -> List[Tuple[str, Any]]:
        """Candidates for `search_query`: [(rank_source, ds_info-like), ...]."""
        ...

    def open_stream(
        self,
        ds_id: str,
        split: str = "train",
        config: Optional[str] = None,
        revision: Optional[str] = None,
        pin_report: Optional[Dict[str, Any]] = None,
    ) -> Tuple[Iterable[Dict[str, Any]], str, Optional[str]]:
        """Open a dataset stream; returns (stream, split_used, config_used)."""
        ...

    def extract_license(self, ds_info: Any) -> Optional[str]:
        """Best-effort upstream license for a discovery object, or None."""
        ...


class HuggingFaceSource:
    """DatasetSource over the existing HF seams — pure delegation.

    Holds the api object and loader callable the caller already resolved
    (harvest_category injects its own api/dataset_loader arguments, so the
    suite's injected doubles keep flowing through the same path as before).
    Every method body resolves its module-global helper at call time —
    never at import — so monkeypatching the module seams keeps working.
    """

    provider: str = HF_PROVIDER

    def __init__(
        self,
        api: Any = None,
        loader: Optional[Callable[..., Iterable[Dict[str, Any]]]] = None,
    ) -> None:
        self.api = api
        self.loader = loader

    def discover(
        self,
        search_query: str,
        top_k: int,
        errors_out: Optional[Dict[str, str]] = None,
        workers: Optional[int] = None,
    ) -> List[Tuple[str, Any]]:
        return fetch_top_datasets(
            self.api,
            search_query,
            top_k,
            errors_out=errors_out,
            workers=workers,
        )

    def open_stream(
        self,
        ds_id: str,
        split: str = "train",
        config: Optional[str] = None,
        revision: Optional[str] = None,
        pin_report: Optional[Dict[str, Any]] = None,
    ) -> Tuple[Iterable[Dict[str, Any]], str, Optional[str]]:
        loader = self.loader if self.loader is not None else hf_load_dataset
        return _open_dataset_stream(
            loader,
            ds_id,
            split=split,
            config=config,
            revision=revision,
            pin_report=pin_report,
        )

    def extract_license(self, ds_info: Any) -> Optional[str]:
        return _extract_dataset_license(ds_info)


def qualified_dataset_key(provider: str, dataset_id: str) -> str:
    """Provider-qualified corpus identity for a dataset id (KAGGLE-1).

    DATA-INTEGRITY INVARIANT (handoff §3.3): the "huggingface" provider
    returns `dataset_id` UNCHANGED — every existing state row, ledger
    entry, staging stem, and provenance sidecar keys the raw HF id, and a
    prefix would silently orphan all of them. Any other provider gets the
    deterministic "<provider>:<dataset_id>" form, which cannot collide
    with an HF id because HF repo ids cannot contain ":".

    Deterministic and injective for reasonable ids (provider ids without
    ':'; HF ids cannot contain ':' by Hub rule). KAGGLE-2 calls this for
    Kaggle datasets; HF call sites keep passing the raw id.

    KAGGLE-2 (the carried KAGGLE-1 item): the provider must be a
    non-empty string WITHOUT ':' — a malformed provider would mint an
    ambiguous key that silently crosses the HF/foreign namespace
    boundary this helper exists to police (an empty provider yields
    '":<id>"', a ':'-bearing provider chains 'a:b:<id>'), so it is
    rejected loudly with ValueError. The HF passthrough itself is
    unchanged.
    """
    if not isinstance(provider, str) or not provider or ":" in provider:
        raise ValueError(
            f"provider must be a non-empty string without ':', got {provider!r}"
        )
    if provider == HF_PROVIDER:
        return dataset_id
    return f"{provider}:{dataset_id}"


# ---------------------------------------------------------------------------
# KAGGLE-2: pinned Kaggle reads — the second DatasetSource.
#
# Scope (handoff §2.1): a Kaggle dataset is ingested ONLY when it is named
# EXPLICITLY in a pin list — owner/dataset + specific version + specific
# file — so every read is deterministic and reviewable. There is
# deliberately NO catalog search here (bounded discovery is a later,
# explicitly opt-in step), no competition data, no private datasets, and no
# notebook outputs; no test touches the live network.
#
# Dependencies (handoff §1): `kagglehub` is an OPTIONAL dependency (pyproject
# [kaggle] extra). Its import is GUARDED and lazy — resolved inside
# _kagglehub_module at call time — so the module imports cleanly with the
# dependency absent (B5) and a missing dependency degrades to the existing
# per-dataset LOAD_ERROR family (B6), never a crash and never a 12th status.
# The `kaggle` client (discovery/metadata) belongs to the later
# bounded-discovery task and is deliberately not imported here.
#
# Identity (B4): KaggleDatasetInfo.id is the PROVIDER-QUALIFIED key
# ("kaggle:owner/dataset", minted through qualified_dataset_key), so a
# Kaggle handle can never collide with an HF id in the state DB, the
# staging stems, the provenance sidecars, or the content ledgers. HF keeps
# the raw id; the raw Kaggle handle rides alongside for the download call.
#
# Pin truth (B2): open_stream sets pin_report["pinned"] = True ONLY when
# the exact configured version+file were the bytes actually opened; the
# report starts at False (fail closed) and a caller-requested revision that
# contradicts the pin raises instead of silently streaming other bytes.
#
# Config surface (handoff §2.2.2 as realizable under the fences — see the
# coder report §1): the R-11 read-coverage pins
# (tests/test_remediation_r11.py: the shipped categories.yaml must use
# EVERY CONFIG_CATEGORY_KEYS entry and vice versa, and the unknown-key
# error names that registry verbatim) freeze the shipped per-category yaml
# surface, and this task must not touch categories.yaml — so the pin lists
# live in a SEPARATE optional file (--kaggle-config PATH), the same
# zero-yaml-surface decision the module already records for --workers /
# --timeout. validate_kaggle_config applies the same bounded-error
# discipline (exact key paths, capped bulleted ConfigError).
# ---------------------------------------------------------------------------

KAGGLE_PROVIDER = "kaggle"
KAGGLE_RANK_SOURCE = "config"

KAGGLE_CONFIG_TOP_KEY = "kaggle_datasets"
CONFIG_KAGGLE_PIN_KEYS = frozenset({"dataset", "version", "file", "license"})

# A Kaggle dataset handle is exactly "<owner>/<slug>" — one '/', no
# whitespace, no path/Windows separators inside either half.
_KAGGLE_HANDLE_RE = re.compile(r"[^/\s\\:]+/[^/\s\\:]+")

_KAGGLEHUB_MISSING_MESSAGE = (
    "the optional 'kagglehub' package is required for pinned Kaggle reads;"
    " install it with `pip install kagglehub` (or the"
    " gemma-dataset-harvester[kaggle] extra)"
)


class KaggleSourceError(RuntimeError):
    """KAGGLE-2: a pinned Kaggle acquisition could not be performed.

    Raised by KaggleSource for a missing optional dependency, a rejected
    handle/file, a failed or contradicted pin resolution, an unsupported
    file format, or a client-side auth/access failure. RuntimeError is
    deliberately a member of EXPECTED_STREAM_ERROR_TYPES, so a mid-scan
    failure isolates to ITS dataset (LOAD_ERROR + bounded error_detail,
    the R-5 backoff matrix) instead of aborting the category — B6, no
    12th status."""


def _kagglehub_module() -> Optional[Any]:
    """The optional kagglehub dependency, imported GUARDED and LAZILY.

    The `try/except ImportError` lives inside this function (never at
    module top level) so the module imports cleanly with kagglehub
    uninstalled (B5); the resolved module is returned at CALL time, which
    also lets tests inject a fake client through sys.modules. Returns
    None when the dependency is absent — callers turn that into a
    KaggleSourceError (a per-dataset failure, B5/B6).
    """
    try:
        import kagglehub
    except ImportError:
        return None
    return kagglehub


def _kagglehub_dataset_download(versioned_handle: str, file_path: str) -> Path:
    """Default pinned-file downloader: kagglehub.dataset_download on the
    VERSIONED handle ("owner/dataset/versions/<n>" — kagglehub's pinned
    form, parse_dataset_handle's NUM_VERSIONED_DATASET_PARTS shape) with
    the dataset-relative file path. A module-level function (not a
    lambda) so tests inject a fake client the same way they inject
    hf_load_dataset."""
    kagglehub_module = _kagglehub_module()
    if kagglehub_module is None:
        raise KaggleSourceError(_KAGGLEHUB_MISSING_MESSAGE)
    return Path(kagglehub_module.dataset_download(versioned_handle, path=file_path))


def _kaggle_file_path_error(value: Any) -> Optional[str]:
    """Bounded defect string for a non-dataset-relative file path (None
    when usable). Mirrors kagglehub's normalize_dataset_path rejections
    (NUL, drive, leading '/', '..', empty components) plus a backslash
    ban, so the validated form is directly usable as the cache key."""
    if not isinstance(value, str) or not value.strip():
        return "must be a non-empty dataset-relative file path"
    if "\x00" in value:
        return "must not contain a null byte"
    if "\\" in value:
        return "must use '/' separators, not backslashes"
    segments = value.split("/")
    if any(segment in ("", ".", "..") for segment in segments):
        return "must be a relative path of non-empty components without '.'/'..'"
    if any(":" in segment for segment in segments):
        return "must not contain ':' (a drive-like path is not dataset-relative)"
    return None


def _kaggle_pin_errors(entry: Any) -> List[str]:
    """Bounded per-entry defect list for ONE pinned entry (empty ==
    valid). ONE validation implementation shared by validate_kaggle_config
    (collects into the bulleted ConfigError) and KaggleSource.__init__
    (raises a loud ValueError for direct callers)."""
    if not isinstance(entry, dict):
        return [
            "must be a mapping with dataset/version/file, got "
            + _bounded_repr(entry)
        ]
    errors: List[str] = []
    extra = set(entry) - CONFIG_KAGGLE_PIN_KEYS
    if extra:
        errors.append(_unknown_keys_message("key(s)", extra, CONFIG_KAGGLE_PIN_KEYS))
    dataset = entry.get("dataset")
    if not isinstance(dataset, str) or not _KAGGLE_HANDLE_RE.fullmatch(dataset):
        errors.append(
            "'dataset' must be a Kaggle handle 'owner/dataset' (exactly one '/',"
            f" no whitespace), got {_bounded_repr(dataset)}"
        )
    version = entry.get("version")
    if isinstance(version, bool) or not isinstance(version, int) or version < 1:
        errors.append(
            "'version' must be a positive integer (the pinned version number),"
            f" got {_bounded_repr(version)}"
        )
    file_defect = _kaggle_file_path_error(entry.get("file"))
    if file_defect is not None:
        errors.append(f"'file' {file_defect}, got {_bounded_repr(entry.get('file'))}")
    license_declared = entry.get("license")
    if license_declared is not None and (
        not isinstance(license_declared, str) or not license_declared.strip()
    ):
        errors.append(
            "'license' must be a non-empty string or null (the dataset's"
            f" declared license), got {_bounded_repr(license_declared)}"
        )
    return errors


def _default_kaggle_cache_dir() -> Path:
    """The bounded download-cache root: $GEMMA_KAGGLE_CACHE_DIR when set,
    else a fixed directory under the system temp dir. Deliberately
    OUTSIDE the corpus output tree — scratch downloads are not corpus
    artifacts, and the staging reconciliation audits everything under
    output_dir. Per-source override: KaggleSource(cache_dir=...)."""
    configured = os.environ.get("GEMMA_KAGGLE_CACHE_DIR")
    if configured:
        return Path(configured)
    return Path(tempfile.gettempdir()) / "gemma_dataset_harvester_kaggle_cache"


class KaggleDatasetInfo:
    """KAGGLE-2 ds_info-like discovery object for ONE pinned entry.

    The pipeline reads .id/.sha/.last_modified via getattr exactly as it
    does for Hub objects. `id` is the PROVIDER-QUALIFIED key
    (qualified_dataset_key(KAGGLE_PROVIDER, handle)) — the single
    identity written to state/staging/provenance (B4); `sha` carries the
    pinned version as its string form (the corpus revision key) and
    `last_modified` is derived from the version alone, so pinning a newer
    version re-enables the dataset in needs_harvest and re-harvests it.
    """

    __slots__ = (
        "id",
        "sha",
        "last_modified",
        "gated",
        "handle",
        "version",
        "file",
        "license_declared",
        "url",
    )

    def __init__(
        self,
        handle: str,
        version: int,
        file: str,
        license_declared: Optional[str],
    ) -> None:
        self.handle = handle
        self.version = version
        self.file = file
        self.license_declared = license_declared
        self.id = qualified_dataset_key(KAGGLE_PROVIDER, handle)
        self.sha = str(version)
        self.last_modified = f"kaggle-v{version}"
        self.gated = False
        self.url = f"https://www.kaggle.com/datasets/{handle}/versions/{version}"

    def __repr__(self) -> str:  # bounded, operator-facing (manifests/logs)
        return (
            f"KaggleDatasetInfo(id={self.id!r}, version={self.version},"
            f" file={self.file!r})"
        )


def _iter_parquet_rows(path: Path) -> Iterator[Dict[str, Any]]:
    """Stream a parquet file row by row (bounded batches). pyarrow is an
    import-time-optional reader dependency: absent -> a loud
    KaggleSourceError for THIS dataset (LOAD_ERROR family), never a
    module-level dependency."""
    try:
        import pyarrow.parquet
    except ImportError as exc:
        raise KaggleSourceError(
            "pyarrow is required to read parquet Kaggle files; install it"
            " with `pip install pyarrow`"
        ) from exc
    reader = pyarrow.parquet.ParquetFile(path)
    for batch in reader.iter_batches(batch_size=1024):
        for row in batch.to_pylist():
            yield row


def _iter_kaggle_file_rows(path: Path) -> Iterator[Dict[str, Any]]:
    """Yield row dicts from ONE downloaded pinned file, by extension:
    .csv (DictReader), .jsonl/.ndjson (one JSON object per non-blank
    line), .parquet (pyarrow). Parse/decode failures raise ValueError
    family exceptions and unsupported formats raise KaggleSourceError —
    every one inside EXPECTED_STREAM_ERROR_TYPES, so the row loop
    isolates the failure to this dataset (LOAD_ERROR, B6)."""
    suffix = path.suffix.lower()
    if suffix == ".csv":
        with path.open("r", encoding="utf-8-sig", newline="") as fh:
            for row in csv.DictReader(fh):
                yield dict(row)
        return
    if suffix in (".jsonl", ".ndjson"):
        with path.open("r", encoding="utf-8") as fh:
            for line in fh:
                line = line.strip()
                if not line:
                    continue
                row = json.loads(line)
                if not isinstance(row, dict):
                    raise KaggleSourceError(
                        f"kaggle jsonl row is not an object: {type(row).__name__}"
                    )
                yield row
        return
    if suffix == ".parquet":
        yield from _iter_parquet_rows(path)
        return
    raise KaggleSourceError(
        f"unsupported pinned-file format {suffix!r} for {path.name!r}"
        f" (supported: .csv, .jsonl/.ndjson, .parquet)"
    )


class KaggleSource:
    """KAGGLE-2: the pinned-Kaggle DatasetSource (the DatasetSource
    protocol: discover / open_stream / extract_license; provider
    KAGGLE_PROVIDER).

    Constructed with the EXPLICITLY configured pin list — one entry per
    dataset the operator reviewed (handle + version + file). discover()
    returns exactly those N candidates under KAGGLE_RANK_SOURCE; there is
    deliberately NO catalog search and top_k never truncates the pin
    list. The optional kagglehub dependency is resolved at call time; a
    download failure (dependency absent, auth, access, bad path) raises
    KaggleSourceError, which the pipeline bounds into the existing
    LOAD_ERROR family (B5/B6). Worker purity (the R-14 contract):
    open_stream touches only the filesystem cache — never the DB, the
    summary, or the logger.
    """

    provider: str = KAGGLE_PROVIDER
    rank_source: str = KAGGLE_RANK_SOURCE

    def __init__(
        self,
        pins: Iterable[Dict[str, Any]],
        cache_dir: Optional[Union[str, Path]] = None,
        downloader: Optional[Callable[[str, str], Path]] = None,
    ) -> None:
        validated: List[Dict[str, Any]] = []
        seen: set = set()
        for index, entry in enumerate(pins):
            defects = _kaggle_pin_errors(entry)
            if defects:
                raise ValueError(
                    f"invalid kaggle pin entry {index}: " + "; ".join(defects)
                )
            key = (entry["dataset"], entry["version"], entry["file"])
            if key in seen:
                raise ValueError(
                    f"duplicate kaggle pin entry {index}: {entry['dataset']!r}"
                    f" version {entry['version']} file {entry['file']!r}"
                )
            seen.add(key)
            license_declared = entry.get("license")
            validated.append(
                {
                    "dataset": entry["dataset"],
                    "version": entry["version"],
                    "file": entry["file"],
                    "license": (
                        license_declared.strip()
                        if isinstance(license_declared, str)
                        else None
                    ),
                }
            )
        self.pins: Tuple[Dict[str, Any], ...] = tuple(validated)
        self._by_qualified_id: Dict[str, Dict[str, Any]] = {
            qualified_dataset_key(KAGGLE_PROVIDER, pin["dataset"]): pin
            for pin in self.pins
        }
        self.cache_dir: Path = (
            Path(cache_dir) if cache_dir is not None else _default_kaggle_cache_dir()
        )
        self._downloader = downloader

    def _kaggle_cache_path(self, pin: Dict[str, Any]) -> Path:
        """The bounded cache location for ONE pinned file: keyed by
        owner/dataset + version + file (B7) — a newer version lands at a
        NEW path and can never reuse or overwrite an older one."""
        owner, _, slug = pin["dataset"].partition("/")
        file_parts = [part for part in pin["file"].split("/") if part not in ("", ".")]
        return self.cache_dir.joinpath(f"{owner}__{slug}", f"v{pin['version']}", *file_parts)

    def _ensure_pinned_file(self, pin: Dict[str, Any]) -> Path:
        """Guarantee the pinned version+file is on disk under the bounded
        cache and return its path. Idempotent for the same version+file:
        a present cache entry is REUSED and the downloader is not called
        again (B7). The copy lands atomically (temp file + fsync +
        os.replace), so a torn download can never be served as a cache
        hit."""
        target = self._kaggle_cache_path(pin)
        if target.is_file():
            return target
        downloader = (
            self._downloader
            if self._downloader is not None
            else _kagglehub_dataset_download
        )
        versioned_handle = f"{pin['dataset']}/versions/{pin['version']}"
        downloaded = Path(downloader(versioned_handle, pin["file"]))
        if not downloaded.is_file():
            raise KaggleSourceError(
                f"kaggle download for {versioned_handle!r} file"
                f" {pin['file']!r} did not produce a file"
            )
        target.parent.mkdir(parents=True, exist_ok=True)
        tmp = target.with_name(f"{target.name}.tmp-{os.getpid()}-{uuid.uuid4().hex[:8]}")
        try:
            with downloaded.open("rb") as src_fh, tmp.open("wb") as dst_fh:
                shutil.copyfileobj(src_fh, dst_fh, length=1024 * 1024)
                dst_fh.flush()
                os.fsync(dst_fh.fileno())
            os.replace(tmp, target)
        finally:
            if tmp.exists():
                try:
                    tmp.unlink()
                except OSError:
                    pass
        return target

    def discover(
        self,
        search_query: str,
        top_k: int,
        errors_out: Optional[Dict[str, str]] = None,
        workers: Optional[int] = None,
    ) -> List[Tuple[str, Any]]:
        """The pinned candidates EXACTLY as configured — NOT a search (B1).

        search_query/top_k/errors_out/workers are accepted for the
        DatasetSource protocol and deliberately ignored: the pin list IS
        the operator's explicit candidate set, so top_k does not truncate
        it and there is no Hub query that could fail. N configured pins
        return N (KAGGLE_RANK_SOURCE, KaggleDatasetInfo) items."""
        return [
            (
                self.rank_source,
                KaggleDatasetInfo(
                    pin["dataset"], pin["version"], pin["file"], pin["license"]
                ),
            )
            for pin in self.pins
        ]

    def open_stream(
        self,
        ds_id: str,
        split: str = "train",
        config: Optional[str] = None,
        revision: Optional[str] = None,
        pin_report: Optional[Dict[str, Any]] = None,
    ) -> Tuple[Iterable[Dict[str, Any]], str, Optional[str]]:
        """Download (bounded cache, B7) and open the pinned version+file.

        Pin truth (B2): pin_report["pinned"] starts False and becomes
        True ONLY when the exact configured version+file were the bytes
        opened; the report also carries the sidecar's additive provenance
        extras (source_version/source_file/source_checksum/source_url).
        A caller-supplied revision that contradicts the pin RAISES (the
        pipeline bounds it into LOAD_ERROR) instead of streaming
        different bytes under a false revision label. The requested
        split/config are echoed unchanged — a Kaggle file exposes no
        split axis, so the canonical ("train", None) defaults make the
        pipeline's bulk shape gate a no-op."""
        if pin_report is not None:
            pin_report["pinned"] = False
        pin = self._by_qualified_id.get(ds_id)
        if pin is None:
            raise KaggleSourceError(
                f"no pinned kaggle entry for dataset id {ds_id!r}"
                f" (configured pinned entries: {len(self.pins)})"
            )
        if revision is not None and str(revision) != str(pin["version"]):
            raise KaggleSourceError(
                f"pinned kaggle acquisition mismatch for {ds_id!r}: config pins"
                f" version {pin['version']} but the caller requested revision"
                f" {str(revision)[:100]!r}"
            )
        path = self._ensure_pinned_file(pin)
        if pin_report is not None:
            pin_report["pinned"] = True
            pin_report["source_version"] = pin["version"]
            pin_report["source_file"] = pin["file"]
            pin_report["source_checksum"] = _file_sha256(path)
            pin_report["source_url"] = (
                f"https://www.kaggle.com/datasets/{pin['dataset']}"
                f"/versions/{pin['version']}"
            )
        return _iter_kaggle_file_rows(path), split, config

    def extract_license(self, ds_info: Any) -> Optional[str]:
        """The declared license captured for the pinned entry
        (config-level, operator-reviewed) — None when the entry declares
        none, in which case the existing license_missing_policy gate
        decides (B3: the declared license or its absence)."""
        return getattr(ds_info, "license_declared", None)


def validate_kaggle_config(
    cfg: Any,
    allowed_categories: Optional[Iterable[str]] = None,
) -> Dict[str, List[Dict[str, Any]]]:
    """KAGGLE-2: schema validation for the optional pinned-Kaggle config
    file (--kaggle-config PATH). The SAME bounded-error discipline as
    validate_config: exact key paths, every embedded value repr bounded,
    first _CONFIG_ERROR_MAX_ITEMS violations reported with a suppression
    count, one bulleted ConfigError. Returns the validated
    {category: [pin, ...]} mapping.

    Shape:
        kaggle_datasets:
          python:
            - dataset: owner/dataset   # exactly one '/', no whitespace
              version: 3               # positive int, the pinned version
              file: data/train.csv     # dataset-relative, '/'-separated
              license: CC0-1.0         # optional declared license (or null)

    `allowed_categories` (the categories.yaml category names, supplied by
    run()) makes a pin category absent from the main config a loud error —
    pins that could never be harvested must not validate silently.
    """
    errors: List[str] = []
    if not isinstance(cfg, dict):
        raise ConfigError(
            "kaggle config root must be a mapping with a"
            f" '{KAGGLE_CONFIG_TOP_KEY}' key"
        )
    extra_top = set(cfg) - {KAGGLE_CONFIG_TOP_KEY}
    if extra_top:
        errors.append(
            _unknown_keys_message(
                "kaggle-config top-level", extra_top, [KAGGLE_CONFIG_TOP_KEY]
            )
        )
    raw_categories = cfg.get(KAGGLE_CONFIG_TOP_KEY)
    if not isinstance(raw_categories, dict) or not raw_categories:
        errors.append(
            f"'{KAGGLE_CONFIG_TOP_KEY}' must be a non-empty mapping of"
            " category name -> list of pinned entries"
        )
        raw_categories = {}
    allowed = (
        set(allowed_categories) if allowed_categories is not None else None
    )
    validated: Dict[str, List[Dict[str, Any]]] = {}
    for cat, entries in raw_categories.items():
        if not isinstance(cat, str) or not cat.strip():
            errors.append(
                f"'{KAGGLE_CONFIG_TOP_KEY}.{cat!r}' must be a non-empty"
                f" string category name, got {_bounded_repr(cat)}"
            )
            continue
        path = f"{KAGGLE_CONFIG_TOP_KEY}.{cat}"
        if allowed is not None and cat not in allowed:
            errors.append(
                f"'{path}' names a category absent from categories.yaml"
                f" (available: {', '.join(sorted(allowed))})"
            )
            continue
        if not isinstance(entries, list) or not entries:
            errors.append(
                f"'{path}' must be a non-empty list of pinned entries, got "
                + _bounded_repr(entries)
            )
            continue
        pins: List[Dict[str, Any]] = []
        seen: set = set()
        for index, entry in enumerate(entries):
            entry_path = f"{path}[{index}]"
            defects = _kaggle_pin_errors(entry)
            for defect in defects:
                errors.append(f"'{entry_path}' {defect}")
            if defects or not isinstance(entry, dict):
                continue
            key = (entry["dataset"], entry["version"], entry["file"])
            if key in seen:
                errors.append(
                    f"'{entry_path}' duplicates an earlier pinned entry"
                    f" (dataset/version/file)"
                )
            seen.add(key)
            license_declared = entry.get("license")
            pins.append(
                {
                    "dataset": entry["dataset"],
                    "version": entry["version"],
                    "file": entry["file"],
                    "license": (
                        license_declared.strip()
                        if isinstance(license_declared, str)
                        else None
                    ),
                }
            )
        if pins:
            validated[cat] = pins
    if errors:
        shown = errors[:_CONFIG_ERROR_MAX_ITEMS]
        message = "invalid kaggle config structure:\n  - " + "\n  - ".join(shown)
        if len(errors) > len(shown):
            message += (
                f"\n  - (+{len(errors) - len(shown)} more violations suppressed;"
                " fix the listed ones and re-run)"
            )
        raise ConfigError(message)
    return validated


def _load_kaggle_datasets_config(
    path: str,
    allowed_categories: Optional[Iterable[str]] = None,
) -> Dict[str, List[Dict[str, Any]]]:
    """Read + validate the --kaggle-config file. Loud pre-work failures
    (the R-9 contract): a missing file, invalid YAML, or a schema
    violation fails BEFORE any lock, DB, or network work."""
    if yaml is None:
        raise RuntimeError(
            "`PyYAML` package is required to read the kaggle config file; install"
            " it with `pip install PyYAML` (see requirements.txt)."
        )
    try:
        text = Path(path).read_text(encoding="utf-8")
    except OSError as exc:
        raise RuntimeError(
            f"--kaggle-config file could not be read: {path} ({exc})"
        ) from exc
    try:
        raw = yaml.safe_load(text)
    except yaml.YAMLError as exc:
        raise RuntimeError(
            f"--kaggle-config file is not valid YAML: {path} ({exc})"
        ) from exc
    return validate_kaggle_config(raw, allowed_categories=allowed_categories)


def _category_dataset_source(
    category: str,
    kaggle_pins: Optional[Dict[str, List[Dict[str, Any]]]],
) -> Optional[KaggleSource]:
    """KAGGLE-2 provider selection at the run() layer: a category listed
    in the --kaggle-config pin mapping is harvested through KaggleSource;
    every other category returns None and harvest_category then builds
    its HuggingFaceSource from its own api/dataset_loader arguments —
    byte-identical to the pre-KAGGLE-2 default for every existing
    category and config (B8: HF stays the default)."""
    if not kaggle_pins:
        return None
    pins = kaggle_pins.get(category)
    if not pins:
        return None
    return KaggleSource(pins)


# ---------------------------------------------------------------------------
# HANDOFF-1 (2026-12-08): HF discovery metadata + the OPT-IN discovery filter.
#
# Measured defect (handoff §2.1, live-verified): with cardData expanded the
# Hub answers `tags: None`, so every discovered candidate carried no
# modality/task/size/language and unusable candidates (modality:3d /
# modality:video datasets, MMLU benchmark permutations) occupied real top-K
# slots. Two additions, both DEFAULT-OFF at the behaviour level:
#
#   * `_discovery_metadata` — a PURE, TOTAL descriptor derived from a
#     DatasetInfo-like object's `tags` attribute. It never raises and never
#     touches the network/IO: tags=None, non-list tags, malformed entries and
#     doubles without a `.tags` attribute all degrade to the empty descriptor.
#   * `--discovery-config PATH` — an OPTIONAL config file (the same
#     zero-yaml-surface decision as --kaggle-config: the R-11 shipped
#     categories.yaml key surface is frozen, so NO key is added to any
#     CONFIG_*_KEYS registry) mapping category name -> filter rule. A category
#     absent from the file keeps the unfiltered default byte-identically.
#
# Filter semantics (handoff §2.2.4, exact):
#   - MISSING METADATA IS KEPT (unknown != bad): a candidate with no tags at
#     all survives every tag-based check. `camel-ai/physics` (no modality
#     tag, task_categories:text-generation) survives modals: ["text"] because
#     its task matches; when its task did NOT match the configured tasks it
#     would be dropped — survival via the task fallback is conditional on the
#     match, per the handoff wording. A candidate with unknown modality and a
#     rule that carries NO `tasks` key is kept (no cross-check available).
#   - `min_size` orders the HF size buckets; a candidate at or above the
#     floor passes; unknown size is kept.
#   - `exclude_variants` drops benchmark-permutation ids (rule documented on
#     _is_benchmark_variant_id); opt-in per category.
#   - filtered-out candidates are counted in summary["discovery_filtered"]
#     (int) — the key is ADDED to the category summary only when a rule is
#     active, so unconfigured runs keep the pre-existing summary key set.
#
# The filter runs in harvest_category AFTER discovery (and the all-sources-
# failed loud abort) and BEFORE the plans loop: a dropped candidate spends no
# state-DB write, no stream open and no LLM call.
# ---------------------------------------------------------------------------

DISCOVERY_CONFIG_TOP_KEY = "discovery"
CONFIG_DISCOVERY_KEYS = frozenset(
    {"modals", "tasks", "min_size", "exclude_variants"}
)

# The HF size-category ladder, ascending. The Hub's size_categories tag
# values are exactly these spellings; ranks feed the min_size floor check.
_HF_SIZE_BUCKETS: tuple = (
    "n<1K",
    "1K<n<10K",
    "10K<n<100K",
    "100K<n<1M",
    "1M<n<10M",
    "10M<n<100M",
    "100M<n<1B",
    "1B<n<10B",
    "10B<n<100B",
    "100B<n<1T",
    "n>1T",
)
_HF_SIZE_BUCKET_RANK: Dict[str, int] = {
    name.lower(): rank for rank, name in enumerate(_HF_SIZE_BUCKETS)
}
# Accepted shorthand spellings for min_size: the bucket whose LOWER bound is
# the named value ("1K" == "1K<n<10K", "1T" == "n>1T"). The smallest bucket's
# name (n<1K) has no shorthand — it is spelled out.
_HF_SIZE_FLOOR_ALIASES: Dict[str, str] = {
    "1k": "1K<n<10K",
    "10k": "10K<n<100K",
    "100k": "100K<n<1M",
    "1m": "1M<n<10M",
    "10m": "10M<n<100M",
    "100m": "100M<n<1B",
    "1b": "1B<n<10B",
    "10b": "10B<n<100B",
    "100b": "100B<n<1T",
    "1t": "n>1T",
}
_MIN_SIZE_HINT = (
    "n<1K | 1K | 10K | 100K | 1M | 10M | 100M | 1B | 10B | 100B | 1T |"
    " a full HF bucket name like 1K<n<10K"
)

# tags' recognized "prefix:value" namespaces -> descriptor keys (the handoff
# §2.2.2 shape). Any other prefix is not a discovery-relevant attribute and
# is ignored.
_DISCOVERY_TAG_PREFIXES: Dict[str, str] = {
    "modality": "modality",
    "task_categories": "task_categories",
    "size_categories": "size_categories",
    "language": "language",
    "format": "format",
}


def _discovery_metadata(ds_info: Any) -> Dict[str, Any]:
    """
    HANDOFF-1: the pure, TOTAL discovery descriptor for ONE candidate —
    {modality, task_categories, size_categories, language, format,
    has_tags} — derived ONLY from the object's `tags` attribute (the Hub
    carries task/size/language on tags; cardData is deliberately not
    consulted here, it is the license carrier).

    Total and side-effect free: never raises, never does IO/network.
    Tolerated inputs:
      - no `.tags` attribute (the suite's doubles) -> empty descriptor;
      - tags=None (what the Hub answers when only cardData is expanded) or
        tags=[] -> empty descriptor, has_tags False;
      - non-list tags (int/float/dict/anything not list/tuple/set/frozenset)
        -> empty descriptor, has_tags False;
      - a bare string is accepted leniently as ONE tag entry;
      - malformed ENTRIES (non-strings, no ':', an unrecognized prefix, an
        empty value) are skipped individually; a tags collection that is
        present but entirely malformed still reports has_tags=True — the
        hub DID answer with tags, they are just unusable.
    Duplicate values collapse (first occurrence wins, order preserved).
    """
    descriptor: Dict[str, Any] = {
        "modality": [],
        "task_categories": [],
        "size_categories": [],
        "language": [],
        "format": [],
        "has_tags": False,
    }
    tags = getattr(ds_info, "tags", None)
    if tags is None:
        return descriptor
    if isinstance(tags, str):
        entries: List[Any] = [tags] if tags.strip() else []
    elif isinstance(tags, (list, tuple, set, frozenset)):
        entries = list(tags)
    else:
        return descriptor
    if not entries:
        return descriptor
    descriptor["has_tags"] = True
    seen: set = set()
    for entry in entries:
        if not isinstance(entry, str):
            continue
        prefix, _, value = entry.partition(":")
        key = _DISCOVERY_TAG_PREFIXES.get(prefix.strip().lower())
        value = value.strip()
        if key is None or not value:
            continue
        marker = (key, value)
        if marker in seen:
            continue
        seen.add(marker)
        descriptor[key].append(value)
    return descriptor


# Benchmark-permutation id families (the `joey234/mmlu-*`,
# `Lots-of-LoRAs/task695_*` family), matched OWNER-AGNOSTICALLY on the slug
# (the id after the last '/'; a bare id is its own slug):
#   1. MMLU family: the slug IS "mmlu" or starts "mmlu-"/"mmlu_" — every
#      re-publication of the MMLU benchmark under prompt permutations
#      (joey234/mmlu-*-chemistry-neg et al.), including the canonical
#      cais/mmlu benchmark itself (a benchmark, not a harvestable corpus).
#   2. Numbered-permutation family: the slug is "task" + digits + a "-" or
#      "_" separator (Lots-of-LoRAs' task695_... prompt-permutation ids).
# Documented false-positive risk (heuristic, opt-in per category): a
# non-benchmark dataset whose slug happens to start with "mmlu-"
# (e.g. "acme/mmlu-annotations") or "task<digits>_" (e.g.
# "acme/task42_checklist") is dropped too. Both shapes are dominated by
# benchmark permutations on the Hub in practice, and the check only runs
# where an operator set exclude_variants: true.
_MMLU_VARIANT_RE = re.compile(r"mmlu(?:[-_].*)?", re.IGNORECASE)
_NUMBERED_TASK_VARIANT_RE = re.compile(r"task\d+(?:[-_].*)?", re.IGNORECASE)


def _is_benchmark_variant_id(ds_id: Any) -> bool:
    """
    HANDOFF-1: True when `ds_id` matches a benchmark-permutation family
    (see the regexes' comment for the exact rule and its false-positive
    risk). Total: non-string / blank / separator-less ids are never
    variants.
    """
    if not isinstance(ds_id, str) or not ds_id.strip():
        return False
    slug = ds_id.strip().rsplit("/", 1)[-1]
    return bool(
        _MMLU_VARIANT_RE.fullmatch(slug)
        or _NUMBERED_TASK_VARIANT_RE.fullmatch(slug)
    )


def _candidate_passes_discovery_filter(
    ds_id: Any,
    meta: Dict[str, Any],
    rule: Dict[str, Any],
) -> bool:
    """
    HANDOFF-1: the keep/drop decision for ONE candidate under ONE
    validated rule. Every configured key is an independent AND-ed check;
    MISSING METADATA IS KEPT by every tag-based check (unknown != bad):

      - modals: at least one modality tag must match. When the candidate
        has NO modality tag it is kept UNLESS it carries task metadata that
        the rule's own `tasks` list can cross-check and CONTRADICTS (the
        camel-ai/physics case survives via its matching task; a candidate
        with a non-matching task does not). No modality + no task tags, or
        a rule without a `tasks` key, is kept.
      - tasks: at least one task tag must match; no task tag is kept.
      - min_size: the candidate's (known) size buckets must reach the
        floor; no/unknown size bucket is kept.
      - exclude_variants: the id must not match a benchmark-permutation
        family (_is_benchmark_variant_id).
    """
    if "modals" in rule:
        modalities = [str(v).lower() for v in meta.get("modality", [])]
        if modalities:
            if not any(v in rule["modals"] for v in modalities):
                return False
        else:
            tasks = [str(t).lower() for t in meta.get("task_categories", [])]
            wanted_tasks = rule.get("tasks")
            if tasks and wanted_tasks is not None and not any(
                t in wanted_tasks for t in tasks
            ):
                return False
    if "tasks" in rule:
        tasks = [str(t).lower() for t in meta.get("task_categories", [])]
        if tasks and not any(t in rule["tasks"] for t in tasks):
            return False
    if "min_size" in rule:
        floor = _HF_SIZE_BUCKET_RANK.get(str(rule["min_size"]).lower())
        if floor is not None:
            ranks = [
                _HF_SIZE_BUCKET_RANK[v.lower()]
                for v in meta.get("size_categories", [])
                if isinstance(v, str) and v.lower() in _HF_SIZE_BUCKET_RANK
            ]
            if ranks and max(ranks) < floor:
                return False
    if rule.get("exclude_variants") and _is_benchmark_variant_id(ds_id):
        return False
    return True


def _apply_discovery_filter(
    candidates: List[Tuple[str, Any]],
    rule: Dict[str, Any],
) -> List[Tuple[str, Any]]:
    """
    HANDOFF-1: apply ONE validated rule to a discovery candidate list
    (the [(rank_source, ds_info), ...] shape the source.discover seam
    returns). ORDER- and tuple-identity-preserving: the kept list is the
    original candidate objects in the original order, so every downstream
    order-sensitive consumer (row loops, claims, manifests) sees exactly
    the pre-filter sequence minus the dropped candidates. Dropped
    candidates are the caller's arithmetic: len(before) - len(after).
    """
    kept: List[Tuple[str, Any]] = []
    for candidate in candidates:
        rank_source, ds_info = candidate
        ds_id = getattr(ds_info, "id", None)
        if _candidate_passes_discovery_filter(ds_id, _discovery_metadata(ds_info), rule):
            kept.append(candidate)
    return kept


def _resolve_min_size_bucket(value: str) -> Optional[str]:
    """The canonical HF bucket name for a min_size spelling (a full bucket
    name or a lower-bound shorthand, case-insensitive), None when unknown."""
    text = value.strip().lower()
    if text in _HF_SIZE_BUCKET_RANK:
        return _HF_SIZE_BUCKETS[_HF_SIZE_BUCKET_RANK[text]]
    return _HF_SIZE_FLOOR_ALIASES.get(text)


def validate_discovery_config(
    cfg: Any,
    allowed_categories: Optional[Iterable[str]] = None,
) -> Dict[str, Dict[str, Any]]:
    """
    HANDOFF-1: schema validation for the optional discovery-filter config
    file (--discovery-config PATH). The SAME bounded-error discipline as
    validate_kaggle_config / validate_config: exact key paths, every
    embedded value repr bounded, first _CONFIG_ERROR_MAX_ITEMS violations
    reported with a suppression count, one bulleted ConfigError. Returns
    the validated {category: rule} mapping — only the configured keys,
    normalized (modals/tasks lowercased for case-insensitive matching;
    min_size resolved to its canonical HF bucket name).

    Shape:
        discovery:
          physics:
            modals: ["text"]            # >= 1 matching modality tag
            tasks: ["text-generation"]  # optional: >= 1 matching task tag
            min_size: "1K"              # optional: drop buckets below this
            exclude_variants: true      # optional: drop benchmark variants

    A category absent from the mapping keeps the unfiltered default; a
    category PRESENT here but absent from categories.yaml (allowed_categories,
    supplied by run()) is a loud error — a rule that could never apply must
    not validate silently (the same contract as validate_kaggle_config).
    """
    errors: List[str] = []
    if not isinstance(cfg, dict):
        raise ConfigError(
            "discovery config root must be a mapping with a"
            f" '{DISCOVERY_CONFIG_TOP_KEY}' key"
        )
    extra_top = set(cfg) - {DISCOVERY_CONFIG_TOP_KEY}
    if extra_top:
        errors.append(
            _unknown_keys_message(
                "discovery-config top-level", extra_top, [DISCOVERY_CONFIG_TOP_KEY]
            )
        )
    raw_categories = cfg.get(DISCOVERY_CONFIG_TOP_KEY)
    if not isinstance(raw_categories, dict) or not raw_categories:
        errors.append(
            f"'{DISCOVERY_CONFIG_TOP_KEY}' must be a non-empty mapping of"
            " category name -> discovery filter rule"
        )
        raw_categories = {}
    allowed = (
        set(allowed_categories) if allowed_categories is not None else None
    )
    validated: Dict[str, Dict[str, Any]] = {}
    for cat, rule in raw_categories.items():
        if not isinstance(cat, str) or not cat.strip():
            errors.append(
                f"'{DISCOVERY_CONFIG_TOP_KEY}.{cat!r}' must be a non-empty"
                f" string category name, got {_bounded_repr(cat)}"
            )
            continue
        path = f"{DISCOVERY_CONFIG_TOP_KEY}.{cat}"
        if allowed is not None and cat not in allowed:
            errors.append(
                f"'{path}' names a category absent from categories.yaml"
                f" (available: {', '.join(sorted(allowed))})"
            )
            continue
        if not isinstance(rule, dict) or not rule:
            errors.append(
                f"'{path}' must be a non-empty mapping of filter keys, got "
                + _bounded_repr(rule)
            )
            continue
        extra = set(rule) - CONFIG_DISCOVERY_KEYS
        if extra:
            errors.append(_unknown_keys_message(f"'{path}'", extra, CONFIG_DISCOVERY_KEYS))
        normalized: Dict[str, Any] = {}
        for key in ("modals", "tasks"):
            if key not in rule:
                continue
            item_path = f"{path}.{key}"
            values = rule[key]
            if not isinstance(values, list) or not values:
                errors.append(
                    f"'{item_path}' must be a non-empty list of strings, got "
                    + _bounded_repr(values)
                )
                continue
            cleaned: List[str] = []
            for index, item in enumerate(values):
                if not isinstance(item, str) or not item.strip():
                    errors.append(
                        f"'{item_path}[{index}]' must be a non-empty string, got "
                        + _bounded_repr(item)
                    )
                    continue
                cleaned.append(item.strip().lower())
            if cleaned:
                normalized[key] = cleaned
        if "min_size" in rule:
            raw = rule["min_size"]
            item_path = f"{path}.min_size"
            if isinstance(raw, bool) or not isinstance(raw, str):
                errors.append(
                    f"'{item_path}' must be an HF size bucket string"
                    f" (accepted: {_MIN_SIZE_HINT}), got {_bounded_repr(raw)}"
                )
            else:
                canonical = _resolve_min_size_bucket(raw)
                if canonical is None:
                    errors.append(
                        f"'{item_path}' is not an HF size bucket"
                        f" (accepted: {_MIN_SIZE_HINT}), got {_bounded_repr(raw)}"
                    )
                else:
                    normalized["min_size"] = canonical
        if "exclude_variants" in rule:
            raw = rule["exclude_variants"]
            if not isinstance(raw, bool):
                errors.append(
                    f"'{path}.exclude_variants' must be a boolean (true/false), got "
                    + _bounded_repr(raw)
                )
            elif raw:
                normalized["exclude_variants"] = True
        if normalized:
            validated[cat] = normalized
    if errors:
        shown = errors[:_CONFIG_ERROR_MAX_ITEMS]
        message = "invalid discovery config structure:\n  - " + "\n  - ".join(shown)
        if len(errors) > len(shown):
            message += (
                f"\n  - (+{len(errors) - len(shown)} more violations suppressed;"
                " fix the listed ones and re-run)"
            )
        raise ConfigError(message)
    return validated


def _load_discovery_config(
    path: str,
    allowed_categories: Optional[Iterable[str]] = None,
) -> Dict[str, Dict[str, Any]]:
    """Read + validate the --discovery-config file. Loud pre-work failures
    (the R-9 contract): a missing file, invalid YAML, or a schema
    violation fails BEFORE any lock, DB, or network work."""
    if yaml is None:
        raise RuntimeError(
            "`PyYAML` package is required to read the discovery config file; install"
            " it with `pip install PyYAML` (see requirements.txt)."
        )
    try:
        text = Path(path).read_text(encoding="utf-8")
    except OSError as exc:
        raise RuntimeError(
            f"--discovery-config file could not be read: {path} ({exc})"
        ) from exc
    try:
        raw = yaml.safe_load(text)
    except yaml.YAMLError as exc:
        raise RuntimeError(
            f"--discovery-config file is not valid YAML: {path} ({exc})"
        ) from exc
    return validate_discovery_config(raw, allowed_categories=allowed_categories)


# ---------------------------------------------------------------------------
# KAGGLE-3: cross-provider duplicate attribution.
#
# Pure attribution, ZERO dedup change: every row the pipeline resolves as
# already-owned content keeps the exact pre-KAGGLE-3 behaviour (same skips,
# same counters, same splits); the attribution counters only record WHO
# already owned the content, so a pilot can measure a provider's unique
# yield against another provider's mirror and prove a mirror cannot inflate
# corpus yield (KAGGLE_IMPLEMENTATION_PLAN step 3/4).
#
# The parse below is DERIVED from the qualified-key scheme
# (qualified_dataset_key) — never a second hard-coded prefix list: HF ids
# are stored RAW (the qualified-key passthrough; Hub ids cannot contain
# ':'), every other provider mints "<provider>:<id>". So the only ':' a
# legitimately stored source_dataset can carry is a qualified-key prefix
# from QUALIFIED_KEY_PROVIDERS; anything else — a colon string that names
# no qualified provider ("weird:literal", "a:b:c") and colon-free ids
# including the legacy "unknown" sentinel — resolves to the HF identity.
# ---------------------------------------------------------------------------

# The non-HF providers the qualified-key scheme mints ids for (HF is
# deliberately absent: its ids stay raw). This frozenset is the SINGLE
# provider-namespace table: qualified_dataset_key writes the
# "<provider>:<id>" form for exactly these providers and
# provider_of_dataset_id parses against it, so when a future provider
# joins the qualified-key scheme, adding it HERE is the whole change —
# the attribution parse, the summary seeding and the bounded tallies
# all follow (no second prefix list exists anywhere).
QUALIFIED_KEY_PROVIDERS = frozenset({KAGGLE_PROVIDER})


def provider_of_dataset_id(dataset_id: str) -> str:
    """Provider that owns a stored dataset id (KAGGLE-3 attribution).

    Rule (derived from qualified_dataset_key, documented for D5):

    - a string whose text before the FIRST ':' is exactly a provider in
      QUALIFIED_KEY_PROVIDERS -> that provider (today: "kaggle:..." ->
      "kaggle", the form KaggleDatasetInfo mints at gh:5868);
    - EVERYTHING else -> HF_PROVIDER ("huggingface"): HF ids are stored
      raw, so a colon-bearing string that does not name a QUALIFIED
      provider ("weird:literal", "a:b:c") cannot be a foreign-provider
      key and is attributed to the HF identity; colon-free ids — raw hub
      ids and the legacy "unknown" sentinel written by the legacy
      re-claim path — resolve the same way.

    Pure, total and bounded: str.partition cannot raise on any str a
    legitimately stored source_dataset could hold, and the return is
    always HF_PROVIDER or a member of QUALIFIED_KEY_PROVIDERS — so the
    attribution counters keyed by it are bounded by construction (no
    arbitrary "<other>" provider names can appear).
    """
    prefix, sep, _rest = str(dataset_id).partition(":")
    if sep and prefix in QUALIFIED_KEY_PROVIDERS:
        return prefix
    return HF_PROVIDER


class _HarvestPlanItem:
    """
    R-14: coordinator-owned per-candidate record. One instance per
    discovered dataset that passed the pre-check phase; the phased
    harvest fills its fields in order (preview rows -> verdict -> row
    loop). Pool workers only ever READ a plan item (its ds_id in the
    preview job, its preview rows in the LLM job); every field WRITE
    happens on the coordinator thread between phases, so no
    synchronization beyond the executor's own submit/join happens-before
    is required.

    LIVE-5: split/config record the dataset-stream choice this item's
    corpus rows come from. They start at the canonical defaults
    ("train"/None), are adopted from the preview result on the
    coordinator thread (the preview worker may have resolved a
    fallback), and ride the accepted-verdict and EMPTY_DATASET
    schema_json recordings as INFORMATIONAL signals — never statuses.
    """

    __slots__ = (
        "ds_id",
        "rank_source",
        "sha",
        "last_mod",
        "license_value",
        "license_note",
        "preview_rows",
        "preview_keys",
        "col_fingerprint",
        "verdict",
        "split",
        "config",
        "preview_revision_pinned",
        # KAGGLE-1: provider id of the source this candidate came from
        # ("huggingface" for the legacy HF path). Informational only —
        # not persisted anywhere new in this task.
        "provider",
    )

    def __init__(
        self,
        ds_id: str,
        rank_source: str,
        sha: Optional[str],
        last_mod: str,
        provider: str = HF_PROVIDER,
    ) -> None:
        self.ds_id = ds_id
        self.rank_source = rank_source
        self.sha = sha
        self.last_mod = last_mod
        self.provider = provider
        self.license_value: Optional[str] = None
        self.license_note: Dict[str, Any] = {}
        self.preview_rows: Optional[List[Dict[str, Any]]] = None
        self.preview_keys: set = set()
        self.col_fingerprint: Optional[str] = None
        self.verdict: Optional[Dict[str, Any]] = None
        # LIVE-5: the loader's canonical request shape until a preview
        # open resolves a fallback.
        self.split: str = "train"
        self.config: Optional[str] = None
        # F2 (audit P0P1-2026-12-02_iter1): truthful preview pin evidence,
        # adopted from the preview result on the coordinator thread.
        # Default False = "no evidence of pinning" (fail closed).
        self.preview_revision_pinned: bool = False


# ---------------------------------------------------------------------------
# P0-2 (remediation report 2026-12-02, "Keep upstream held-out splits out of
# training"): explicit source-split roles. LIVE-5's fallback restored yield by
# choosing the FIRST available split when `train` is absent — which could be
# `test`/`validation`/`dev`, routing evaluation data into the training corpus.
# The policy: training acquisition prefers train-role names (train + explicit
# aliases), NEVER falls back to a NAMED evaluation split (withheld), and an
# unknown role (e.g. `filedata`) stays allowed but is flagged in the record
# payload for review. Both roles are operator-configurable (keys
# `train_split_aliases` / `heldout_source_splits` in the `harvester` section;
# DEFAULT-BOTH, same pattern as the license pair).
DEFAULT_TRAIN_SPLIT_ALIASES: Tuple[str, ...] = ("train", "training")
DEFAULT_HOLDOUT_SOURCE_SPLITS: Tuple[str, ...] = (
    "test",
    "validation",
    "val",
    "dev",
    "eval",
    "evaluate",
    "holdout",
)
# Single-writer seam (the RUN_PARALLEL_SETTINGS / verifier-seam pattern):
# run() resolves the config ONCE per run()-entry before any pool exists;
# every consumer reads it inline. Tests may mutate it directly.
SPLIT_ROLE_POLICY: Dict[str, Tuple[str, ...]] = {
    "train_aliases": DEFAULT_TRAIN_SPLIT_ALIASES,
    "holdout_splits": DEFAULT_HOLDOUT_SOURCE_SPLITS,
}


def _apply_split_role_policy(global_cfg: Dict[str, Any]) -> None:
    """
    Resolves the split-role policy from the config (P0-2), run()-entry only:
    resets to the module defaults FIRST, then applies present keys — one
    process running two configs can never inherit the previous run's policy.
    validate_config guarantees list-of-non-empty-strings when present.
    """
    SPLIT_ROLE_POLICY["train_aliases"] = tuple(
        str(item).strip().lower()
        for item in global_cfg.get("train_split_aliases", DEFAULT_TRAIN_SPLIT_ALIASES)
        if isinstance(item, str) and item.strip()
    ) or tuple(DEFAULT_TRAIN_SPLIT_ALIASES)
    SPLIT_ROLE_POLICY["holdout_splits"] = tuple(
        str(item).strip().lower()
        for item in global_cfg.get("heldout_source_splits", DEFAULT_HOLDOUT_SOURCE_SPLITS)
        if isinstance(item, str) and item.strip()
    ) or tuple(DEFAULT_HOLDOUT_SOURCE_SPLITS)


def _source_split_role(split_name: Any) -> str:
    """
    The source split's role under SPLIT_ROLE_POLICY: "train" (eligible for
    training acquisition), "holdout" (a named evaluation split — never
    harvested into training), or "other" (review flag, e.g. `filedata`).
    Case-insensitive, whitespace-trimmed; non-string names are "other".

    Audit P0P1-2026-12-02_iter1 (F3): HOLDOUT takes PRECEDENCE over the
    train-alias list. A name configured into BOTH lists (the conflicting-
    role case the audit flags) resolves to "holdout" here AND in the
    fallback chooser below AND in the export gate — a conflicting entry
    can never acquire or export training eligibility. (The resolver is
    the single classification point: precedence here enforces evaluation
    protection everywhere the role is consulted, including tests that
    mutate SPLIT_ROLE_POLICY directly.)
    """
    if not isinstance(split_name, str):
        return "other"
    name = split_name.strip().lower()
    if not name:
        return "other"
    if name in SPLIT_ROLE_POLICY["holdout_splits"]:
        return "holdout"
    if name in SPLIT_ROLE_POLICY["train_aliases"]:
        return "train"
    return "other"


def _function_accepts_kwarg(fn: Any, kwarg: str) -> bool:
    """
    True when `fn` can be called with keyword `kwarg` (an explicit named
    parameter or a **kwargs sink). Used to pass `revision` into the Hub
    loader/metadata seams WITHOUT breaking the suite's test doubles, whose
    signatures intentionally mirror only the pre-P0 shape. Un-inspectable
    callables fail CLOSED (False): the call proceeds unversioned, exactly
    the pre-P0 behavior, instead of a TypeError mid-stream.
    """
    try:
        params = inspect.signature(fn).parameters
    except (TypeError, ValueError):
        return False
    for param in params.values():
        if param.kind is inspect.Parameter.VAR_KEYWORD:
            return True
        if param.name == kwarg:
            return True
    return False


# P1-5 (remediation report, "Isolate stream failures to the failing
# dataset"): the stream/transport failure classes a mid-scan exception is
# CLASSIFIED against at the dataset boundary. OSError covers ConnectionError
# and (3.10+) TimeoutError; ValueError covers UnicodeDecodeError and
# json.JSONDecodeError; RuntimeError covers PEP-479's
# "generator raised StopIteration". Anything OUTSIDE these families
# (KeyError/TypeError/AttributeError/AssertionError/...) is a software or
# invariant failure and stays LOUD at category level, per the report's
# "keep software and publication invariant failures visible".
EXPECTED_STREAM_ERROR_TYPES: Tuple[type, ...] = (
    OSError,
    EOFError,
    ValueError,
    RuntimeError,
)


def _choose_fallback_split(names: Optional[Iterable[str]]) -> Optional[str]:
    """
    LIVE-5: pick the fallback split from a get_dataset_split_names
    result. Prefers the FIRST train-role name in the API's own order
    (the hub returns splits in a stable order; preserving it keeps the
    fallback deterministic — no sorting, no set()). P0-2 (remediation
    report 2026-12-02): NAMED EVALUATION SPLITS are refused — a dataset
    whose only splits are test/validation/dev/... yields None (no
    fallback available; the caller re-raises the original error and the
    dataset load-errors) so upstream hold-out data can never enter the
    training corpus via the fallback. Unknown roles (e.g. `filedata`)
    stay allowed but are flagged by the caller via _source_split_role.
    Blank/empty names and non-string entries are skipped; None (and an
    empty sequence) yield None.
    """
    if names is None:
        return None
    first_usable: Optional[str] = None
    for name in names:
        if not isinstance(name, str) or not name.strip():
            continue
        if _source_split_role(name) == "train":
            return name
        if first_usable is None and _source_split_role(name) != "holdout":
            first_usable = name
    return first_usable


def _choose_fallback_config(names: Optional[Iterable[str]]) -> Optional[str]:
    """
    LIVE-5: pick the fallback config from a get_dataset_config_names
    result — the FIRST non-empty name in the API's own order (there is
    no canonical config name to prefer; "default" is not universal).
    None (and an empty sequence) yield None — no fallback available.
    """
    if names is None:
        return None
    for name in names:
        if isinstance(name, str) and name.strip():
            return name
    return None


def _open_dataset_stream(
    loader: Callable[..., Iterable[Dict[str, Any]]],
    ds_id: str,
    split: str = "train",
    config: Optional[str] = None,
    revision: Optional[str] = None,
    pin_report: Optional[Dict[str, Any]] = None,
) -> Tuple[Iterable[Dict[str, Any]], str, Optional[str]]:
    """
    LIVE-5: open a streaming dataset view, falling back to the first
    available split and/or config when the hub refuses the requested
    shape. Returns (stream, split_used, config_used) — the caller
    records the choice as an INFORMATIONAL schema_json signal (never a
    status; the taxonomy stays frozen at 11).

    P0-1 (remediation report 2026-12-02, "Pin dataset bytes to the
    recorded revision"): when the caller supplies a non-None `revision`
    AND the loader (or metadata seam) can accept it — probed via
    inspect.signature so the suite's loader doubles keep their pre-P0
    signatures — it is passed through on EVERY attempt (initial and
    fallback) and on both metadata lookups, so the preview and bulk
    opens can never follow upstream `main` independently. A loader that
    cannot take `revision` fails CLOSED to the pre-P0 behavior (the
    caller's shape/role checks and the export gate's provenance rules
    still apply).

    Attempt plan (bounded at THREE opens per call):
      1. the requested (split, config) — `name` is passed to the loader
         ONLY when config is not None, so every existing test double
         with the (ds_id, split, streaming) signature keeps working;
      2. on a "Bad split" error: the first available split
         (hf_get_dataset_split_names via _choose_fallback_split), the
         config request unchanged — retried once. The split metadata
         call is CONFIG-AWARE (iteration-2 QAQC defect, live-verified
         on vidore/vidore_v3_physics): the real get_dataset_split_names
         RAISES "Config name is missing." for config-set datasets when
         asked without config_name, so a resolved config is passed
         through as config_name=current_config (the bare ds_id call is
         kept only while no config is known);
      3. on a "Config name is missing" / "pick one among the available
         configs" error (including one raised BY attempt 2): the first
         available config (hf_get_dataset_config_names via
         _choose_fallback_config), the split request as attempt 2
         resolved it — retried once.

    Each fallback class retries at most once; the class order per
    failed attempt is split-then-config (the live failure shape: a
    config-set dataset is asked for a split first and answers with the
    config error). If every attempt fails, the LAST exception is
    raised — the caller bounds its text into LOAD_ERROR's
    error_detail. A seam call that itself raises (Hub outage while
    listing splits) degrades to the original stream error — the
    dataset records LOAD_ERROR exactly as pre-LIVE-5, never a crash.

    Purity (the R-14 worker contract): touches no DB, no summary, no
    log — safe on a preview pool thread.

    Audit P0P1-2026-12-02_iter1 (F2, truthful pin evidence): when
    `pin_report` is a dict, this function records whether the revision
    was ACTUALLY enforced — `pin_report["pinned"]` is True only when a
    non-None revision was supplied AND the loader accepted the kwarg.
    A compatibility loader without the `revision` parameter reports
    pinned=False (the call proceeds unpinned, pre-P0 behavior), and the
    caller writes that truth into the provenance sidecar; the export
    gate blocks an unpinned acquisition from export. The 3-tuple return
    shape is unchanged (the suite's stream-opener tests unpack it).
    """
    current_split: str = split
    current_config: Optional[str] = config
    split_retry_used = False
    config_retry_used = False
    last_error: Optional[Exception] = None
    # P0-1: the revision kwarg, built once — passed on every attempt.
    rev_kwargs: Dict[str, Any] = (
        {"revision": revision}
        if revision is not None and _function_accepts_kwarg(loader, "revision")
        else {}
    )
    # F2: truthful pin evidence for the caller's provenance sidecar.
    if pin_report is not None:
        pin_report["pinned"] = bool(rev_kwargs)
    for _attempt in range(3):
        try:
            if current_config is not None:
                stream = loader(
                    ds_id,
                    name=current_config,
                    split=current_split,
                    streaming=True,
                    **rev_kwargs,
                )
            else:
                stream = loader(ds_id, split=current_split, streaming=True, **rev_kwargs)
            return stream, current_split, current_config
        except Exception as exc:
            last_error = exc
            message = str(exc).lower()
            if (
                not split_retry_used
                and "bad split" in message
                and hf_get_dataset_split_names is not None
            ):
                split_retry_used = True
                try:
                    # Iteration-2 QAQC defect (live-verified on
                    # vidore/vidore_v3_physics): the real
                    # get_dataset_split_names RAISES "Config name is
                    # missing." for config-set datasets when called
                    # without config_name — so the split lookup must be
                    # CONFIG-AWARE: a config resolved by attempt 1's
                    # config fallback (or supplied by the caller) rides
                    # along as config_name. P0-1: the lookup is also
                    # revision-pinned when the seam accepts it.
                    split_kwargs: Dict[str, Any] = dict(rev_kwargs)
                    if current_config is not None:
                        split_kwargs["config_name"] = current_config
                    split_names = hf_get_dataset_split_names(ds_id, **split_kwargs)
                    chosen = _choose_fallback_split(split_names)
                except Exception:
                    # The metadata lookup is best-effort: degrade to the
                    # original stream error (LOAD_ERROR stands).
                    raise last_error
                if chosen and chosen != current_split:
                    current_split = chosen
                    continue
                raise last_error
            if (
                not config_retry_used
                and (
                    "config name is missing" in message
                    or "pick one among the available configs" in message
                )
                and hf_get_dataset_config_names is not None
            ):
                config_retry_used = True
                try:
                    cfg_kwargs: Dict[str, Any] = dict(rev_kwargs)
                    chosen_cfg = _choose_fallback_config(
                        hf_get_dataset_config_names(ds_id, **cfg_kwargs)
                    )
                except Exception:
                    raise last_error
                if chosen_cfg and chosen_cfg != current_config:
                    current_config = chosen_cfg
                    continue
                raise last_error
            # Unrecognized failure, retries exhausted, or no fallback
            # available: the last exception stands.
            raise last_error
    # Unreachable — every iteration above returns or raises — kept so
    # the control flow is total for readers.
    raise last_error  # pragma: no cover


def _preview_fetch(
    source: DatasetSource, item: _HarvestPlanItem
) -> Tuple[Optional[List[Dict[str, Any]]], Optional[str], Optional[str], Optional[str], bool]:
    """
    R-14 phase-1 worker body: open this dataset's PREVIEW stream, pull at
    most 3 rows, close the stream. Runs inline on the coordinator when
    workers <= 1, else on a pool thread — pure either way: no DB, no
    summary mutation, no FRESHNESS_STRATEGIES read, no print (the carried
    R-13/R-11 constraints). KAGGLE-1: the open goes through the caller's
    DatasetSource (`source`) instead of a bare loader callable.

    The R-12 (M-4) lifecycle is per-dataset and unchanged: the preview
    stream is closed and discarded BEFORE the (cache-or-LLM) verdict —
    the pre-R-12 code idled this iterator across the up-to-60s LLM call
    and then resumed it for bulk consumption, which HTTP-range-backed
    HF streaming must never do. The preview references die with this
    frame (the pre-R-14 `del stream, iterator` line's intent); the BULK
    stream is a separate fresh open in the coordinator's row loop.

    LIVE-5: the open goes through _open_dataset_stream, so a "Bad
    split" / "Config name is missing" dataset is fetched from its first
    available split/config instead of load-erroring; the resolved
    (split, config) ride the return tuple for the coordinator to adopt
    onto the plan item. On ANY failure the split/config halves are
    (None, None) — nothing was loaded, so there is no choice to record.

    Exceptions are converted here into a bounded error string (M-6
    discipline) — the COORDINATOR records LOAD_ERROR; a worker never
    records anything.

    P0-1: the open is revision-pinned (`revision=item.sha`) — the
    preview bytes are the recorded revision's bytes, not a moving head.
    P1-5: the stream is closed in a `finally` — a mid-preview read
    error (the pre-P1-5 code closed only on the success path) releases
    the stream before the error string is returned.

    Audit P0P1-2026-12-02_iter1 (F2): the 5th tuple half is the
    TRUTHFUL pin evidence for the provenance sidecar — True only when
    the loader actually accepted and received the revision kwarg. A
    compatibility loader without the kwarg reports False and the
    resulting acquisition stays BLOCKED from export (UNPINNED provenance).
    """
    stream: Any = None
    pin_report: Dict[str, Any] = {}
    try:
        stream, used_split, used_config = source.open_stream(
            item.ds_id, split=item.split, config=item.config, revision=item.sha,
            pin_report=pin_report,
        )
        preview_pinned = bool(pin_report.get("pinned"))
        preview_rows: List[Dict[str, Any]] = []
        iterator = iter(stream)
        for _ in range(3):
            try:
                preview_rows.append(next(iterator))
            except StopIteration:
                break
        # Closing on the EMPTY_DATASET path too: the stream answered, it
        # is simply finished. (P1-5: the finally below owns the close on
        # EVERY path — success, empty, and read failure alike.)
        return preview_rows, None, used_split, used_config, preview_pinned
    except Exception as exc:
        return None, str(exc)[:500], None, None, False
    finally:
        if stream is not None:
            _close_stream_best_effort(stream)


def _llm_fetch(
    item: _HarvestPlanItem,
    category: str,
    modality: str,
    llm_cfg: Dict[str, Any],
    llm_timeout: float,
) -> Tuple[Optional[Dict[str, Any]], Optional[str], Optional[str]]:
    """
    R-14 phase-2 worker body: the blocking Gemma schema-map call — the
    50-60s-per-call surface Opt-5 targets. Runs inline on the
    coordinator when workers <= 1, else on a pool thread. ask_gemma_
    schema_map is resolved from the module namespace AT CALL TIME (so
    the established monkeypatch seam keeps working), and every reply
    already flows through the R-1 parse_schema_map choke point inside
    it, including the single repair re-prompt.

    Exception classification is done here (workers never touch the DB):
    a SchemaMapError becomes a ("SCHEMA_INVALID", bounded detail)
    result; ANY other failure — transport, HTTP, the per-call timeout
    raising at the urlopen socket layer — becomes ("GEMMA_ERROR",
    bounded detail). The coordinator records; the R-5 backoff matrix
    is applied by record_result exactly as in the serial baseline.
    """
    try:
        schema_map = ask_gemma_schema_map(
            dataset_id=item.ds_id,
            category=category,
            modality=modality,
            sample_rows=item.preview_rows or [],
            model=llm_cfg["model"],
            base_url=llm_cfg["base_url"],
            api_key=llm_cfg["api_key"],
            timeout=llm_timeout,
        )
        return schema_map, None, None
    except SchemaMapError as exc:
        return None, "SCHEMA_INVALID", str(exc)[:500]
    except Exception as exc:
        return None, "GEMMA_ERROR", str(exc)[:500]


def harvest_category(
    category: str,
    cat_cfg: Dict[str, Any],
    global_cfg: Dict[str, Any],
    api: Any,
    state_db: HarvesterStateDB,
    dataset_loader: Optional[Callable[..., Iterable[Dict[str, Any]]]] = None,
    workers: Optional[int] = None,
    llm_timeout: Optional[float] = None,
    source: Optional[DatasetSource] = None,
    discovery_filter: Optional[Dict[str, Any]] = None,
) -> Dict[str, Any]:
    # R-14 (Opt-5): resolve this call's parallelism settings FIRST —
    # cheap argument validation precedes even the loader dependency
    # guard, mirroring run()'s pre-work flag validation. Explicit
    # arguments win; omitted (None) falls back to RUN_PARALLEL_SETTINGS,
    # the run()-wired seam — initialised to the exactly-serial baseline
    # and then STICKY (auditor R-14 iter-3 RC2): run() rewrites it once
    # per entry, so a direct call made AFTER a run() inherits that
    # run's values; pass workers/llm_timeout explicitly to be
    # independent of run() history. Loud validation mirrors
    # derive_max_chars's direct-caller contract: run() already rejected
    # garbage flags before any work; a direct caller passing an unusable
    # value gets the same loud ValueError instead of a silent clamped
    # surprise.
    resolved_workers = workers if workers is not None else RUN_PARALLEL_SETTINGS["workers"]
    if isinstance(resolved_workers, bool) or not isinstance(resolved_workers, int) or resolved_workers < 1:
        raise ValueError(f"workers must be an integer >= 1, got {resolved_workers!r}")
    resolved_llm_timeout = (
        llm_timeout if llm_timeout is not None else RUN_PARALLEL_SETTINGS["llm_timeout"]
    )
    if (
        isinstance(resolved_llm_timeout, bool)
        or not isinstance(resolved_llm_timeout, (int, float))
        or resolved_llm_timeout <= 0
    ):
        raise ValueError(
            f"llm_timeout must be a positive number of seconds, got {resolved_llm_timeout!r}"
        )

    loader = dataset_loader or hf_load_dataset
    if loader is None:
        raise RuntimeError("`datasets` package is required when no custom dataset_loader is supplied.")

    # KAGGLE-1: resolve the dataset source. Omitted (`source=None`) — the
    # shape every existing caller and the whole suite uses — the HF source
    # is built from THIS call's own api/dataset_loader arguments, so
    # injected doubles keep flowing through the identical delegation path
    # (fetch_top_datasets / _open_dataset_stream / _extract_license) with
    # call-time module-global resolution. A caller-supplied `source`
    # (KAGGLE-2's pinned-Kaggle path later) replaces all four call sites
    # below wholesale; api/dataset_loader stay untouched and unchanged.
    if source is None:
        source = HuggingFaceSource(api=api, loader=loader)

    out_dir = Path(global_cfg["output_dir"]) / category
    out_dir.mkdir(parents=True, exist_ok=True)

    llm_cfg = global_cfg["local_llm"]
    max_rows = global_cfg["max_samples_per_dataset"]
    holdout_ratio = global_cfg["eval_holdout_ratio"]
    # R-11 (M-2): the per-category `seq_len` config key (dead pre-R-11)
    # derives this category's record-size budget:
    # derive_max_chars(seq_len) = seq_len * 4 clamped to
    # [MAX_CHARS_FLOOR, MAX_CHARS_CAP]. A missing key keeps the
    # pre-R-11 universal 1200 via DEFAULT_SEQ_LEN. validate_config
    # guarantees a positive int when the key is present (run() path);
    # direct callers with a garbage value get derive_max_chars's loud
    # ValueError rather than a silent default.
    max_chars = derive_max_chars(cat_cfg.get("seq_len", DEFAULT_SEQ_LEN))
    # R-8 (H-4): license gate config. Both license keys are DEFAULT-BOTH
    # (carried R-9 asymmetry unified by R-11): a missing key falls back
    # to the module default (single default source:
    # DEFAULT_LICENSE_ALLOWLIST / DEFAULT_LICENSE_MISSING_POLICY);
    # validate_config checks present values.
    license_allowlist = _license_allowlist_from_config(global_cfg.get("license_allowlist"))
    block_missing_license = (
        str(global_cfg.get("license_missing_policy") or DEFAULT_LICENSE_MISSING_POLICY)
        .strip()
        .lower()
        == "block"
    )

    summary = {
        "category": category,
        "datasets_checked": 0,
        "datasets_skipped": 0,
        "datasets_harvested": 0,
        "datasets_rejected": 0,
        "train_rows": 0,
        "eval_rows": 0,
        "quarantined": 0,
        "duplicates_skipped": 0,
        "cross_category_duplicates": 0,
        # KAGGLE-3: per-owning-provider attribution of duplicate rows.
        # Seeded from the qualified-key namespace table so the keys are
        # DETERMINISTIC and BOUNDED ("huggingface" first, then qualified
        # providers sorted): provider_of_dataset_id can only return these
        # names, so no arbitrary "<other>" key can ever appear. Counts
        # rows that did NOT enter the corpus, attributed to the OWNER's
        # provider — exactly the category-presence skips and same-scan
        # repeats that make up duplicates_skipped, so
        # sum(duplicate_sources) == duplicates_skipped holds. The
        # global-claim branch (cross-category duplicates) is NOT counted:
        # those rows ARE staged under the owner's split (saved_count,
        # train_rows/eval_rows), i.e. they entered the corpus. All guarded
        # counters keep their exact pre-KAGGLE-3 semantics and values.
        "duplicate_sources": {
            provider: 0
            for provider in sorted(QUALIFIED_KEY_PROVIDERS | {HF_PROVIDER})
        },
        # ---- R-9 additions (carried R-1/R-3/R-4/R-5/R-8 summaries) ----
        # Explicit position on HARVESTED_DUP_ONLY (carried R-5 audit, R-9
        # rules): it is deliberately NOT counted in datasets_harvested.
        # datasets_harvested pairs with train_rows/eval_rows as the
        # "new corpus rows materialized this run" signal; a dup-only
        # dataset staged nothing new (its content is in the corpus via
        # the first owner), so counting it there would overstate corpus
        # growth. datasets_dup_only gives it distinct, non-lossy
        # visibility of its own.
        "datasets_dup_only": 0,
        # Per-run status counters over the FROZEN 11-status taxonomy
        # (no 12th status; R-12's TRUNCATED IS a schema_json signal, not
        # a status — see the row-loop truncation decision below). Counted
        # from the status STORED by record_result,
        # so a zero-yield recording that hits the attempt cap surfaces
        # here as yield_exhausted (its terminal status), not
        # harvested_empty. error_exhausted completes the dead-letter pair
        # (brief named yield_exhausted; ERROR_EXHAUSTED is its transient-
        # family twin and is counted for symmetry). Transient/count-capped
        # intermediates (GEMMA_ERROR, LOAD_ERROR, EMPTY_DATASET) and
        # ERROR_EXHAUSTED's pre-escalation recordings have no dedicated
        # counter: per-dataset visibility comes from the manifest's
        # per-dataset entries (R-9 run loop).
        "schema_invalid": 0,
        "harvested_empty": 0,
        "yield_exhausted": 0,
        "error_exhausted": 0,
        "license_blocked": 0,
        # R-9 (carried R-2): unattributable staging files (no readable
        # first record — crash-torn or externally corrupted) observed by
        # start-of-category reconciliation; the files are left in place
        # by policy, so the warning is the only visible trace.
        "staging_warnings": [],
        # R-12 (M-3): per-rank-source discovery failures, staging_warnings
        # list pattern (carried R-9 audit: "list-counter, surfaced per
        # rank source in manifest"): bounded "<source>: <Type>: <message>"
        # strings, empty when every source answered. Non-empty => the
        # category's candidate set may be short because the Hub refused
        # some rank sources this run. The count is len(list).
        "discovery_errors": [],
        # R-13 (Opt-1): schema-map cache counters (bounded scalars — the
        # brief's counter surface; the summary rides
        # manifest["categories"] verbatim, so the manifest is the
        # "second run, unchanged columns -> 0 LLM calls" evidence without
        # a manifest-structure change). hits = verdicts rehydrated from
        # the cache through the strict choke point; misses = verdict
        # consultations (LLM path or poisoned row), failed attempts
        # included — a cache row that fails re-validation counts as a
        # miss and is overwritten by the fresh validated map, and a
        # consultation that ends in SCHEMA_INVALID / GEMMA_ERROR was
        # still a consultation. Datasets that never reach the verdict
        # block (skipped, LICENSE_BLOCKED, EMPTY_DATASET, LOAD_ERROR)
        # count in neither, so hits+misses is exactly the dataset-verdict
        # consultations this run.
        "schema_cache_hits": 0,
        "schema_cache_misses": 0,
        # R-16 (carried R-11 audit (a), closes G4): per-category
        # visibility of the two config-derived knobs a consumer cannot
        # otherwise see without docstring archaeology. max_chars is
        # this category's seq_len-derived record budget
        # (derive_max_chars; the G4 gap was the PASSTROUGH strategies
        # being invisible — an operator could not tell from the
        # manifest that sympy/factual categories skip freshness
        # checking entirely). freshness_strategy is the RESOLVED
        # strategy NAME (the run()-wired FRESHNESS_STRATEGIES table
        # entry; "passthrough" when the category maps to no strategy).
        # Harvest mode only: revise_category has no max_chars budget
        # (it processes already-staged records) and re-audits through
        # the same resolved strategy, which the run header's config
        # already names.
        "max_chars": max_chars,
        "freshness_strategy": FRESHNESS_STRATEGIES.get(category, "passthrough"),
    }

    def _record_item(
        item: _HarvestPlanItem,
        status: str,
        records_saved: int = 0,
        quarantined: int = 0,
        schema_map: Optional[Dict[str, Any]] = None,
    ) -> str:
        """
        record_result wrapper for the pre-row-loop phases (R-9 counter
        contract, R-14 re-hosted on the plan item): records this
        dataset's outcome and advances the per-run status counters from
        the STORED status (post normalization / dead-letter escalation).
        The item's license_value rides every recording exactly as the
        pre-R-14 per-iteration wrapper did. COORDINATOR-only by
        construction: every call site is a main-thread phase.
        """
        stored = state_db.record_result(
            item.ds_id,
            category,
            item.rank_source,
            item.sha,
            item.last_mod,
            status,
            records_saved=records_saved,
            quarantined=quarantined,
            schema_map=schema_map,
            license=item.license_value,
        )
        counter = _STATUS_SUMMARY_KEYS.get(stored)
        if counter is not None:
            summary[counter] += 1
        return stored

    # R-12 (M-3): capture per-rank-source discovery failures instead of
    # the pre-R-12 silent swallow — an auth failure, rate limit, or
    # network error previously degraded a category to "zero candidates
    # harvested" with an all-zeros summary and no warning. R-14: the
    # three sources run concurrently when resolved_workers > 1 (the
    # merge stays RANK_SOURCES-ordered; see fetch_top_datasets).
    discovery_errors: Dict[str, str] = {}
    # KAGGLE-1: discovery goes through the resolved source (delegating to
    # fetch_top_datasets for the HF source — same call shape, same
    # RANK_SOURCES merge/error ordering).
    candidates = source.discover(
        cat_cfg["search_query"],
        top_k=global_cfg["top_k"],
        errors_out=discovery_errors,
        workers=resolved_workers,
    )
    if discovery_errors:
        summary["discovery_errors"] = [
            f"{source}: {message}" for source, message in discovery_errors.items()
        ]
    # Loud abort (M-3): when EVERY rank source failed there is nothing to
    # harvest AND nothing to skip — returning the all-zeros summary above
    # would be exactly the silent-failure mode the audit flagged. Raise
    # instead: run()'s per-category isolation (R-9) turns this into the
    # manifest's category-level {"category", "error"} entry, counts the
    # category as failed, and the run exits nonzero, while the
    # incremental manifest keeps covering every previously completed
    # category. Raised BEFORE the staging heal block on purpose: a
    # category that discovers nothing does no corpus work this run, and
    # the staging set (the source of truth) stays exactly as the last
    # successful run materialized it. One or two failing sources with at
    # least one ANSWERING source never reach this branch — the harvest
    # proceeds, the summary's discovery_errors list surfaces the partial
    # outage, and a source that answered with zero results is a success
    # (fetch_top_datasets contract above).
    if len(discovery_errors) == len(RANK_SOURCES):
        raise RuntimeError(
            "all rank sources failed ("
            + "; ".join(
                f"{source}: {discovery_errors[source]}"
                for source in RANK_SOURCES
                if source in discovery_errors
            )
            + ")"
        )

    # HANDOFF-1: the OPT-IN discovery filter (default OFF). With no rule
    # for this category (the default — no --discovery-config, or the
    # category absent from it) NOTHING here executes: candidate list,
    # order, counters and outputs are byte-identical to the pre-HANDOFF-1
    # behaviour, and the `discovery_filtered` summary key is never added
    # (the same conditional-summary-key shape as `discovery_empty` below —
    # normal runs keep the existing summary key set). With a rule, the
    # filter runs AFTER discovery (and the all-sources-failed loud abort)
    # and BEFORE the plans loop, so a dropped candidate spends no state-DB
    # write, no stream open and no LLM call; the drop count is recorded in
    # summary["discovery_filtered"] (int) so the reduction is visible,
    # never silent. Missing metadata is KEPT (unknown != bad) — the exact
    # per-check semantics live on _candidate_passes_discovery_filter.
    if discovery_filter:
        before_filter = len(candidates)
        candidates = _apply_discovery_filter(candidates, discovery_filter)
        summary["discovery_filtered"] = before_filter - len(candidates)
        if summary["discovery_filtered"]:
            LOG.info(
                f"'{category}': discovery filter dropped "
                f"{summary['discovery_filtered']} of {before_filter} candidate(s)"
            )

    # LIVE-4 (live/LIVE_RUN_NOTES.md 2026-11-30 finding 3): a search_query
    # that matches NOTHING on the Hub used to be a silent no-op —
    # datasets_checked: 0, discovery_errors: [], exit 0 — which hid a
    # broken query ("power systems grid") for a whole production pass.
    # This branch is the complement of the loud abort above: here every
    # source that ANSWERED did so with zero results (a success by the
    # fetch_top_datasets contract, so the category still runs), possibly
    # with the partial failures below carried in discovery_errors. One
    # operator-facing WARNING names the category and the exact query so
    # the config bug surfaces on the FIRST run, and the SPARSE
    # discovery_empty summary flag (set HERE ONLY — normal runs keep the
    # existing summary key set) gives the manifest a machine-readable
    # marker. Deliberately unchanged: the exit code (no raise — zero data
    # is an ops signal, not a failure), the 11-status taxonomy, and
    # discovery_errors semantics. Coordinator-thread only: this runs
    # after fetch_top_datasets's discovery pool has already joined and
    # before the row-loop pools exist (the row-loop phases below own the
    # workers), so the R-14 print-safety contract is not affected. The
    # line is
    # newline-sanitized (R-16 discipline) even though every component is
    # already bounded — the discovery_errors entries at
    # _describe_exception, category/query from operator config.
    if not candidates:
        zero_msg = (
            f"WARNING '{category}': discovery returned ZERO candidates for"
            f" search_query '{cat_cfg['search_query']}' — check search_query"
            " against the Hub; the category harvests nothing this run"
        )
        # HANDOFF-1: when a discovery rule is active the zero can be the
        # FILTER's doing, not the query's — name the drop count so the
        # operator fixes the right thing. Only reachable with a rule, so
        # the unconfigured message text is byte-identical to before.
        if summary.get("discovery_filtered"):
            zero_msg += (
                f"; the discovery filter dropped {summary['discovery_filtered']}"
                " candidate(s)"
            )
        if discovery_errors:
            zero_msg += (
                "; partial discovery failures: "
                + "; ".join(summary["discovery_errors"])
            )
        LOG.warning(_sanitize_single_line(zero_msg, 800))
        summary["discovery_empty"] = True

    # R-2 (C-2): versioned outputs. The staging directory
    # <out>/<category>/staging/ is the source of truth; train/eval/
    # quarantine.jsonl are materialized views of it. Compaction runs at
    # category start (self-healing: legacy-tree ingestion, crashed-run
    # staging reconciliation, torn materializations, phantom presence rows)
    # and again at category end so the files are current when
    # harvest_category returns.
    _migrate_legacy_tree(out_dir, category, state_db)
    summary["staging_warnings"] = _reconcile_staging_versions(out_dir, category, state_db)
    summary["staging_warnings"].extend(_sweep_crash_tmp_files(out_dir))
    _compact_category(out_dir, category, state_db, holdout_ratio)

    # ------------------------------------------------------------------
    # R-14 (Opt-5): the per-candidate work is PHASED. The pre-R-14 loop
    # ran every step per dataset in one pass; the phases below run the
    # same steps, in the same per-dataset order, for the whole candidate
    # list — so the two blocking per-dataset steps (preview streams and,
    # on a cache miss, the Gemma call) execute CONCURRENTLY on a bounded
    # pool (--workers), while everything that touches the state DB,
    # staging files, or summary counters stays on the coordinator
    # thread.
    #
    # THREAD-SAFETY MAP (binding constraints carried from R-13/R-11;
    # every call site's thread is enumerated and pinned by
    # tests/test_remediation_r14.py):
    #   COORDINATOR (this thread) — all HarvesterStateDB calls
    #     (needs_harvest, lookup_schema_map, store_schema_map,
    #     record_result, dataset_row, presence/content claims), all
    #     staging writes/purges/compaction, all summary-counter
    #     mutation, all print output, and every check_freshness call
    #     (the row loop; FRESHNESS_STRATEGIES was wired once, at
    #     run()-entry, before any pool existed).
    #   POOL WORKERS (only when workers > 1; otherwise the same code
    #     runs inline on the coordinator) — _preview_fetch and
    #     _llm_fetch ONLY: stream open/pull/close and the Gemma HTTP
    #     call + parse_schema_map. Pure with respect to shared state: no
    #     DB handle (HarvesterStateDB.conn is check_same_thread=True —
    #     a worker-side DB call would raise ProgrammingError), no
    #     FRESHNESS_STRATEGIES read, no summary mutation, no print.
    #
    # OUTPUT-EQUIVALENCE argument (serial vs parallel, pinned by the
    # byte-comparison tests in tests/test_remediation_r14.py): the
    # candidate order is fixed by fetch_top_datasets' source-order
    # merge; every phase consumes results in candidate order; the row
    # loops — and therefore content-claim/presence attribution and
    # staging-write order — run in candidate order on the coordinator;
    # compaction enumerates staging in sorted order (R-2/R-4 —
    # _corpus_staging_files/_quarantine_staging_files sort, verified,
    # no change needed). The one order that differs from the pre-R-14
    # single-pass loop is the per-STATUS grouping of record_result
    # calls ACROSS datasets (e.g. a later dataset's EMPTY_DATASET now
    # precedes an earlier dataset's HARVESTED). No observable output
    # depends on that grouping: state rows are keyed
    # (dataset_id, category) and independent, per-dataset attempt
    # streaks are sequences within one dataset only, summary counters
    # count the same multiset, and the manifest reads rows ORDER BY
    # dataset_id (R-9, category_rows).
    #
    # Memory note (bounded by construction): preview rows — at most 3
    # per candidate — stay in memory from the preview phase until the
    # row loop that consumes their count; that is top_k x 3 small dicts
    # per category, released when harvest_category returns. The
    # alternative (re-fetching previews per row loop) would double the
    # transport cost; holding them is the documented trade-off.
    # ------------------------------------------------------------------

    plans: List[_HarvestPlanItem] = []
    for rank_source, ds_info in candidates:
        summary["datasets_checked"] += 1
        ds_id = ds_info.id
        sha = getattr(ds_info, "sha", None)
        last_mod = str(getattr(ds_info, "last_modified", ""))
        item = _HarvestPlanItem(ds_id, rank_source, sha, last_mod, provider=source.provider)

        if not state_db.needs_harvest(ds_id, category, sha, last_mod):
            summary["datasets_skipped"] += 1
            continue

        # R-8 (H-4): license gate — the earliest skip point where a state-DB
        # recording is possible (post needs_harvest, pre stream-open/LLM, so
        # a blocked license spends neither; under R-14 that also means no
        # worker job is ever dispatched for a blocked dataset). The license
        # rides on the discovery object (cardData enrichment; None when
        # discovery could not supply one — legacy hubs / test doubles).
        # LICENSE_BLOCKED is terminal-for-this-version (R-5 taxonomy):
        # re-enabled only by an upstream version change, never by a timer
        # or attempt cap.
        # KAGGLE-1: the license read goes through the source (delegating to
        # _extract_dataset_license for the HF source).
        license_value = source.extract_license(ds_info)
        item.license_value = license_value
        if license_value is None:
            if block_missing_license:
                _record_item(
                    item,
                    "LICENSE_BLOCKED",
                    schema_map={"reason": "license information unavailable; blocked by license_missing_policy=block"},
                )
                continue
            # Permissive missing-license policy: proceed, but mark every
            # recording for this dataset with a visible warning.
            item.license_note["license_warning"] = (
                "license information unavailable; proceeded under license_missing_policy=allow"
            )
        elif not _license_allowed(license_value, license_allowlist):
            _record_item(
                item,
                "LICENSE_BLOCKED",
                schema_map={"reason": f"license {license_value!r} not matched by license_allowlist"[:500]},
            )
            continue
        plans.append(item)

    # ---- phase 1: preview streams (blocking; pool when workers > 1).
    # The per-dataset R-12 lifecycle is unchanged — open, pull at most
    # 3 rows, CLOSE before the verdict; the fresh bulk stream is opened
    # by the row loop below. Results come back in candidate order
    # regardless of completion order.
    preview_results = _run_jobs(
        [(lambda item=item: _preview_fetch(source, item)) for item in plans],
        resolved_workers,
    )
    verdict_pending: List[_HarvestPlanItem] = []
    for item, (preview_rows, preview_error, preview_split, preview_config, preview_pinned) in zip(
        plans, preview_results
    ):
        if preview_error is not None:
            # Engineering note (DB/staging interplay, pre-row-loop
            # failures): after a pre-row-loop failure the DB row's sha
            # describes the FAILED version, while the physical corpus
            # still holds the previous version's staging. Harmless by
            # construction: reconcile only acts on status HARVESTED,
            # and needs_harvest re-runs this dataset.
            # R-5/M-6: short code in status; bounded detail in schema_json
            # (the error string was bounded inside the worker).
            # LIVE-5: deliberately NO split/config here — the error
            # detail stands alone (nothing loaded, no choice recorded).
            _record_item(
                item,
                "LOAD_ERROR",
                schema_map={**item.license_note, "error_detail": preview_error},
            )
            continue
        # LIVE-5: adopt the worker's resolved stream choice on the
        # COORDINATOR thread before the verdict phase (plan-item fields
        # are coordinator-written per the R-14 thread-safety map). A
        # preview_split of None cannot happen on a successful open, but
        # defaulting keeps the item's canonical "train" rather than a
        # None ever reaching schema_json.
        if preview_split:
            item.split = preview_split
        item.config = preview_config
        # F2 (audit P0P1-2026-12-02_iter1): coordinator-adopted TRUTHFUL
        # preview pin evidence (plan-item fields are coordinator-written
        # per the R-14 thread-safety map); it rides the provenance
        # sidecar and the export gate blocks an unpinned acquisition.
        item.preview_revision_pinned = preview_pinned
        if not preview_rows:
            # The stream answered, it is simply finished (R-12: the
            # preview stream was still closed on this path; EMPTY_DATASET
            # is version-stable, R-5). LIVE-5: the recording carries the
            # resolved split (always) and config (only when one was
            # chosen) — informational schema_json signals, not statuses.
            empty_payload: Dict[str, Any] = {
                **item.license_note,
                "split": item.split,
            }
            if item.config is not None:
                empty_payload["config"] = item.config
            _record_item(
                item,
                "EMPTY_DATASET",
                schema_map=empty_payload,
            )
            continue
        item.preview_rows = preview_rows
        verdict_pending.append(item)

    # ---- phase 1.5: cache verdicts (coordinator — the DB lookup is
    # main-thread-only per the R-13 binding). The [carried R-12, BINDING]
    # pipeline shape is untouched per dataset: preview stream closed
    # before the (cache-or-LLM) verdict, fresh bulk stream opened after
    # it; a hit never reuses the preview iterator.
    llm_pending: List[_HarvestPlanItem] = []
    for item in verdict_pending:
        # R-13 (Opt-1): the preview-column union — ONE computation shared
        # by the cache key and the R-3 harvest-site re-validation below
        # (ask_gemma_schema_map derives its own identical union from
        # sample_rows[:3] == preview_rows: the preview pull is capped at
        # 3 rows).
        preview_keys = {key for row in item.preview_rows for key in row}
        item.preview_keys = preview_keys
        # P1-7: the cache key now composes the column union with the
        # resolved stream shape, the preview rows' feature types, the
        # model identity and the prompt text — a verdict can no longer
        # be served after any of those inputs changed (the legacy
        # column-only keys simply miss once and are re-consulted).
        item.col_fingerprint = _schema_cache_fingerprint(
            preview_keys,
            _preview_feature_types(item.preview_rows),
            item.split,
            item.config,
            str(llm_cfg.get("model") or ""),
        )
        # R-16 (R-13 lever): --no-schema-cache — this run's verdicts
        # bypass cache READS (fresh LLM consultation for every dataset;
        # fresh maps are still stored, healing any poisoned row). The
        # run()-owned switch, read ONCE per item on the coordinator.
        cached_raw = (
            state_db.lookup_schema_map(category, item.ds_id, item.col_fingerprint)
            if SCHEMA_CACHE_READS_ENABLED
            else None
        )
        if cached_raw is not None:
            try:
                # [carried R-1, BINDING] rehydrate through the ONE strict
                # choke point with the LIVE preview keys — the stored
                # bytes are untrusted state-DB content, so fence
                # stripping, JSON parsing, literal-bool coercion, and
                # column-existence validation all re-run. A poisoned or
                # torn row (hallucinated column, non-coercible boolean,
                # broken JSON) raises SchemaMapError here, falls through
                # to the LLM path as a MISS, and the fresh validated map
                # overwrites the poisoned row below. A cached REJECTED
                # map rehydrates to the identical canonical rejection
                # and records REJECTED_BY_GEMMA exactly as the LLM path
                # would — without an LLM call.
                item.verdict = parse_schema_map(cached_raw, preview_keys)
                summary["schema_cache_hits"] += 1
                continue
            except SchemaMapError:
                item.verdict = None
        summary["schema_cache_misses"] += 1
        llm_pending.append(item)

    # ---- phase 2: Gemma verdicts for the misses (blocking; pool when
    # workers > 1). This is the 50-60s-per-call surface the task row
    # targets. Cache hits above were resolved WITHOUT dispatching a
    # worker, so a steady-state re-run spends zero LLM calls (R-13
    # interplay preserved: the cache must never be bypassed by
    # speculative dispatch).
    llm_results = _run_jobs(
        [
            (
                lambda item=item: _llm_fetch(
                    item, category, cat_cfg["modality"], llm_cfg, resolved_llm_timeout
                )
            )
            for item in llm_pending
        ],
        resolved_workers,
    )

    # ---- phase 3: verdict intake (coordinator, candidate order): record
    # failures, store successes into the cache.
    for item, (schema_map, error_kind, error_detail) in zip(llm_pending, llm_results):
        if error_kind == "SCHEMA_INVALID":
            _record_item(
                item,
                "SCHEMA_INVALID",
                schema_map={**item.license_note, "reason": error_detail},
            )
            continue
        if error_kind == "GEMMA_ERROR":
            # R-5/M-6: short code in status; bounded detail in schema_json
            # (the pre-R-5 form embedded str(exc) into the status column).
            # The per-call timeout surfaces here too: a timed-out Gemma
            # call is a transient GEMMA_ERROR — backoff matrix untouched.
            _record_item(
                item,
                "GEMMA_ERROR",
                schema_map={**item.license_note, "error_detail": error_detail},
            )
            continue
        # R-13 (Opt-1): cache WRITE — the post-validation canonical
        # map only (parse_schema_map output, all-literal by
        # construction, hence JSON-serializable). Both verdicts are
        # stored (see the schema_map_cache table comment); the
        # SCHEMA_INVALID / GEMMA_ERROR paths `continue`d above, so an
        # unusable reply or a flaky endpoint caches nothing and
        # retries naturally on the next eligible attempt.
        state_db.store_schema_map(category, item.ds_id, item.col_fingerprint, schema_map)
        item.verdict = schema_map

    # ---- phase 4: sequential per-dataset row loops (coordinator only —
    # the carried R-6/L-8 scope ruling: staging writers, content claims
    # and compaction stay strictly single-threaded; parallelism is
    # confined to the blocking fetch/LLM phases above). Candidate order
    # is preserved, so content-claim attribution is byte-identical to
    # the serial baseline.
    for item in plans:
        schema_map = item.verdict
        if schema_map is None:
            # Recorded in an earlier phase (skipped / LICENSE_BLOCKED /
            # EMPTY_DATASET / LOAD_ERROR / SCHEMA_INVALID / GEMMA_ERROR).
            continue
        ds_id = item.ds_id
        rank_source = item.rank_source
        sha = item.sha
        last_mod = item.last_mod
        license_value = item.license_value
        license_note = item.license_note
        preview_rows = item.preview_rows
        preview_keys = item.preview_keys

        def _record(
            status: str,
            records_saved: int = 0,
            quarantined: int = 0,
            schema_map: Optional[Dict[str, Any]] = None,
            license: Optional[str] = None,
        ) -> str:
            """
            record_result wrapper (R-9): records this dataset's outcome and
            advances the per-run status counters above from the STORED
            status (post normalization / dead-letter escalation). Same
            arguments and DB semantics as the underlying call.
            """
            stored = state_db.record_result(
                ds_id,
                category,
                rank_source,
                sha,
                last_mod,
                status,
                records_saved=records_saved,
                quarantined=quarantined,
                schema_map=schema_map,
                license=license,
            )
            counter = _STATUS_SUMMARY_KEYS.get(stored)
            if counter is not None:
                summary[counter] += 1
            return stored

        if schema_map.get("accept") is not True:
            _record(
                "REJECTED_BY_GEMMA",
                schema_map={**license_note, **schema_map},
                license=license_value,
            )
            summary["datasets_rejected"] += 1
            continue

        # R-3 (C-3): re-validate the schema map against the preview-row key
        # union BEFORE consuming rows, regardless of the map's provenance
        # (LLM reply, R-13 cache rehydration, or an injected/monkeypatched
        # return). An accept=true map whose target_col is absent from the
        # rows would make every normalize_row call yield nothing.
        # preview_keys is the same single per-item computation shared
        # with the cache key (the R-13 hoist, re-hosted on the plan item
        # by R-14).
        target_col = schema_map.get("target_col")
        if not isinstance(target_col, str) or target_col not in preview_keys:
            reason = (
                f"target_col {repr(target_col)[:120]} not present in dataset rows "
                f"(available: {', '.join(sorted(preview_keys))[:200]})"
            )
            _record(
                "SCHEMA_INVALID",
                schema_map={**license_note, "reason": reason[:500]},
                license=license_value,
            )
            continue

        # R-12 (M-4): open a FRESH stream for the bulk pass AFTER the LLM
        # verdict — never resume the preview iterator. Re-opening re-yields
        # the preview rows, and that is CORRECT, not double-processing: the
        # preview rows were only INSPECTED for the schema verdict, and the
        # pre-R-12 code likewise re-examined them in its row loop
        # (all_rows = list(preview_rows) + pulled rows). R-4's content
        # ownership (handled_shas within this dataset, the DB presence
        # ledger across datasets/runs) makes any true re-encounter a
        # counted duplicate skip, so deterministic sources yield identical
        # outcomes — and a non-deterministic one simply contributes
        # whatever its fresh stream yields. A fresh-open failure after
        # acceptance records LOAD_ERROR like the preview open would have
        # (bounded detail, R-5 backoff applies) instead of killing the
        # category mid-loop.
        # LIVE-5: the fresh open goes through _open_dataset_stream with
        # the PREVIEW-RESOLVED split/config (usually the same "train"/
        # None the loader canonicalizes; the fallback-resolved choice
        # when the preview needed one).
        # P0-1 (remediation report 2026-12-02): the open is
        # REVISION-PINNED (`revision=sha`) and its resolved shape is
        # REQUIRED to match the schema decision — the pre-P0 code
        # silently adopted a different fallback resolution here, which
        # could stream different bytes (or a different split/config)
        # than the ones Gemma judged. A mismatch is a moving/upstream-
        # changed source: LOAD_ERROR with a restart-qualification
        # detail, never a silent shape change.
        try:
            bulk_pin_report: Dict[str, Any] = {}
            # KAGGLE-1: the fresh bulk open goes through the source as well.
            stream, bulk_split, bulk_config = source.open_stream(
                ds_id, split=item.split, config=item.config, revision=sha,
                pin_report=bulk_pin_report,
            )
            bulk_revision_pinned = bool(bulk_pin_report.get("pinned"))
            bulk_iterator = iter(stream)
        except Exception as exc:
            _record(
                "LOAD_ERROR",
                schema_map={**license_note, "error_detail": str(exc)[:500]},
                license=license_value,
            )
            continue
        # P0-1: the bulk config/split MUST match the schema decision, or
        # qualification restarts (the dataset load-errors this run and is
        # re-attempted under the R-5 backoff).
        if (bulk_split, bulk_config) != (item.split, item.config):
            _close_stream_best_effort(stream)
            _record(
                "LOAD_ERROR",
                schema_map={
                    **license_note,
                    "error_detail": (
                        f"bulk open resolved (split={bulk_split!r}, config={bulk_config!r})"
                        f" but the schema decision was formed on (split={item.split!r},"
                        f" config={item.config!r}); restarting qualification against a"
                        " stable revision"
                    )[:500],
                },
                license=license_value,
            )
            continue
        # P0-2: split-role guard (defense in depth — the fallback chooser
        # can no longer return a holdout role, so this fires only when the
        # canonical/default stream shape itself is a named evaluation
        # split). Such a dataset is withheld from the training corpus.
        if _source_split_role(bulk_split) == "holdout":
            _close_stream_best_effort(stream)
            _record(
                "LOAD_ERROR",
                schema_map={
                    **license_note,
                    "error_detail": (
                        f"source split {bulk_split!r} is a held-out split; withheld"
                        " from the training corpus by the split-role policy"
                    )[:500],
                },
                license=license_value,
            )
            continue
        # LIVE-5: the schema_json signals record the split/config THIS
        # open actually used — identical to the preview-chosen
        # (item.split/item.config) by the shape gate above; the sparse
        # "split_role" signal (added to the payload below) flags any
        # non-train-role source split for review.
        record_split, record_config = bulk_split, bulk_config

        saved_count = 0
        quar_count = 0
        # R-5 (carried R-4): per-dataset duplicate-skip count — the signal
        # for the dup-aware status below. (summary["duplicates_skipped"]
        # stays the run-level counter; per-dataset visibility is R-9.)
        dup_skip_count = 0
        # KAGGLE-3: per-dataset duplicate-of-provider tally for KAGGLE
        # readers only (HF schema_json payloads gain nothing — the D1
        # byte-identity). Maps each OWNER provider to the number of THIS
        # dataset's rows SKIPPED as duplicates of content first owned by a
        # DIFFERENT dataset of that provider (category-presence skips; the
        # global-claim path stages the row under the owner's split, so it
        # is neither a skip nor tallied here, and because the row ENTERS
        # the corpus it is not counted in the summary's duplicate_sources
        # either). Keys come from
        # provider_of_dataset_id's bounded output set; written sorted.
        reader_is_kaggle = provider_of_dataset_id(ds_id) == KAGGLE_PROVIDER
        dup_of_provider: Dict[str, int] = {}
        # R-2 stage-then-claim buffer (binding handoff (a)): records are
        # buffered in memory and staged durably AFTER the row loop; presence
        # claims are only made once the physical staging file is on disk —
        # a claim without a record (the phantom-presence loss vector) is
        # impossible by construction now.
        pending_records: List[Dict[str, Any]] = []
        pending_quarantine: List[Dict[str, Any]] = []
        # Content shas handled by this dataset's row loop: the in-loop half
        # of the (sha256(full_code), category) dedup key (the DB presence
        # ledger, claimed post-staging, is the cross-dataset/cross-run
        # half — it already covered the previous, claim-before-write order).
        handled_shas: set = set()
        harvest_stamp = datetime.now(timezone.utc).isoformat()
        # R-12 (M-5): rows_scanned counts every source row EXAMINED by the
        # bulk scan — pulled from the fresh stream AND run through the
        # dedup/normalize/freshness pipeline — including rows dropped as
        # unmapped, oversize, or duplicate. The pre-R-12 code pre-pulled
        # its whole budget into a list and then examined a prefix of it;
        # merging pull and process here means no row is ever fetched
        # without being examined (and counted).
        rows_scanned = 0
        # R-12 (M-5): scan budget — the pre-R-12 code pulled at most
        # max_rows * 2 rows BEYOND the preview rows; the fresh-stream
        # design re-yields the preview rows as part of the scan, so the
        # budget below preserves the exact examined-row ceiling
        # (2 * max_samples_per_dataset + preview rows).
        scan_cap = max_rows * 2 + len(preview_rows)
        # R-12 (M-5): True when the scan ended on OUR CAP — not on stream
        # exhaustion and not on the saved target. Feeds the truncation
        # decision after the loop.
        scan_cap_reached = False
        # P1-5 (remediation report, "Isolate stream failures to the
        # failing dataset"): set when a mid-scan PULL raises an expected
        # read/transport failure — the dataset then records
        # LOAD_ERROR(phase=scan) and the category CONTINUES with the
        # next dataset; the previously published contribution stays
        # (no staging, no purge). Software/invariant failures outside
        # EXPECTED_STREAM_ERROR_TYPES are not classified here and stay
        # loud at category level.
        scan_error: Optional[str] = None
        # EXEC-1A (stage D): per-dataset test-payload census, accumulated
        # across THIS scan and REWRITTEN every scan (the R-12
        # rows_scanned/truncated semantics — it describes the LAST scan,
        # not the ledger). Five explicit-zero counters (the
        # duplicate_of_provider idiom, KAGGLE-3); the RECORDED key is
        # sparse (E3), the local counters always exist. INFORMATIONAL
        # ONLY: no admission, dedup, freshness, status, or re-eligibility
        # decision ever consults it (E6).
        payload_census: Dict[str, int] = {name: 0 for name in TEST_PAYLOAD_CLASSES}
        # EXEC-1B (stage B): per-dataset execution-stats sink, installed
        # ONLY when this category's RESOLVED strategy is io_exec and only
        # for the duration of THIS dataset's scan (the census/truncated
        # last-scan idiom). The strategy callable adds its per-record
        # delta from the coordinator thread — the R-14 contract already
        # pins that every check_freshness call runs here, never on a
        # pool worker. Snapshot taken right after the row loop, before
        # any recording path continues.
        io_exec_strategy_on = (
            FRESHNESS_STRATEGIES.get(category, "passthrough") == "io_exec"
        )
        if io_exec_strategy_on:
            _io_exec_stats_begin()
        for _ in range(scan_cap):
            if saved_count >= max_rows:
                break
            try:
                raw_row = next(bulk_iterator)
            except StopIteration:
                break
            except EXPECTED_STREAM_ERROR_TYPES as scan_exc:
                scan_error = f"{type(scan_exc).__name__}: {str(scan_exc)[:400]}"
                break
            rows_scanned += 1
            # R-11: max_chars is this category's seq_len-derived budget.
            norm_records = normalize_row(raw_row, category, ds_id, schema_map, max_chars=max_chars)
            # EXEC-1A (E2): classify every record normalize_row produced
            # for this source row ONCE, at normalization time — BEFORE the
            # dedup/freshness/claim decisions below — so the census counts
            # the SCANNED SOURCE PAYLOAD (like rows_scanned), regardless of
            # admission outcome: duplicate-skipped and quarantined records
            # are counted exactly like staged ones, and records past the
            # saved-target break are still normalized output. The
            # classifier never executes the payload (see the EXEC-1A block
            # above normalize_row).
            for census_record in norm_records:
                payload_census[classify_test_payload(census_record.get("unit_tests"))] += 1
            for rec in norm_records:
                if saved_count >= max_rows:
                    break
                # R-4 (C-4), unified dedup: the exact-duplicate key is
                # (sha256(full_code), category) via the presence ledger.
                # Consulted BEFORE the freshness check, so quarantined rows
                # never claim and already-present content is never
                # re-audited. content_index remains ONLY the split owner.
                content_sha = _content_sha256(rec["full_code"])
                if content_sha in handled_shas:
                    # Same content twice within this dataset's rows.
                    summary["duplicates_skipped"] += 1
                    dup_skip_count += 1
                    # KAGGLE-3: the already-present content is THIS
                    # dataset's own earlier row — the owner is the reader
                    # itself, so the skip attributes to its own provider.
                    summary["duplicate_sources"][
                        provider_of_dataset_id(ds_id)
                    ] += 1
                    continue
                presence = state_db.lookup_category_occurrence(content_sha, category)
                if presence is not None:
                    # Exact duplicate of content already written into THIS
                    # category (by this or another dataset, whatever the
                    # global owner): skip the write entirely.
                    summary["duplicates_skipped"] += 1
                    dup_skip_count += 1
                    # KAGGLE-3: attribute the skip to the OWNER's provider
                    # (first_source_dataset) — never the reader's. A Kaggle
                    # mirror of HF content therefore counts under
                    # "huggingface" and vice versa; the self-presence
                    # rewrite below (owner == reader) attributes to the
                    # reader itself. Counter values are untouched.
                    owner_provider = provider_of_dataset_id(
                        presence["first_source_dataset"]
                    )
                    summary["duplicate_sources"][owner_provider] += 1
                    if reader_is_kaggle and presence["first_source_dataset"] != ds_id:
                        dup_of_provider[owner_provider] = (
                            dup_of_provider.get(owner_provider, 0) + 1
                        )
                    if presence["first_source_dataset"] == ds_id:
                        # R-2 self-presence rewrite (the C-2 purge trap):
                        # this dataset's superseded-version staging is
                        # purged below, so content that survives the
                        # version bump must be re-staged into THIS
                        # version's file — otherwise the presence skip
                        # would silently delete it from the corpus. The
                        # rewrite is silent w.r.t. train_rows/eval_rows
                        # (not a NEW corpus row); saved_count keeps the
                        # ratified "present in corpus" semantics
                        # (idempotent, R-4).
                        rec["sha"] = _dataset_sha_key(sha)
                        rec["harvested_at"] = harvest_stamp
                        pending_records.append(rec)
                        handled_shas.add(content_sha)
                        saved_count += 1
                    continue

                is_fresh, reasons = check_freshness(rec, category)
                if not is_fresh:
                    rec["audit_failures"] = reasons
                    rec["sha"] = _dataset_sha_key(sha)
                    rec["harvested_at"] = harvest_stamp
                    pending_quarantine.append(rec)
                    handled_shas.add(content_sha)
                    quar_count += 1
                    summary["quarantined"] += 1
                    continue

                claim = state_db.lookup_content(content_sha)
                if claim is not None:
                    # Globally owned: the stored split beats the current
                    # eval_holdout_ratio forever (R-4 invariant). A foreign
                    # owner additionally counts as a cross-category
                    # duplicate — once, on the first occurrence in this
                    # category (the skip branch above handles the rest).
                    split = claim["split"]
                    if claim["first_category"] != category:
                        summary["cross_category_duplicates"] += 1
                    # KAGGLE-3: the content is already owned globally, but
                    # this branch is deliberately NOT attributed to
                    # duplicate_sources: the row IS staged below
                    # (pending_records.append, saved_count += 1,
                    # train_rows/eval_rows) — it ENTERS the corpus under the
                    # owner's split exactly as before. duplicate_sources
                    # counts skipped rows only, so attributing here would
                    # break the skip-only invariant
                    # sum(duplicate_sources) == duplicates_skipped; only the
                    # same-scan and category-presence branches (true skips,
                    # above) attribute. Counter values are untouched.
                else:
                    split = "eval" if is_eval_holdout(rec, holdout_ratio) else "train"
                    state_db.claim_content(content_sha, split, ds_id, category)
                rec["sha"] = _dataset_sha_key(sha)
                rec["harvested_at"] = harvest_stamp
                pending_records.append(rec)
                handled_shas.add(content_sha)
                if split == "eval":
                    summary["eval_rows"] += 1
                else:
                    summary["train_rows"] += 1
                saved_count += 1
        else:
            # for-else: the range ran out WITHOUT a break — neither stream
            # exhaustion nor the saved target ended the scan; our own cap
            # did.
            scan_cap_reached = True

        # EXEC-1B: close the stats scope FIRST — the snapshot describes
        # exactly THIS scan's row loop. A scan_error path below records a
        # LOAD_ERROR without stats (the recording never reaches the
        # census write); --revise re-audits install no sink at all.
        io_exec_stats = _io_exec_stats_end() if io_exec_strategy_on else None

        # R-12 (M-5): TRUNCATED — our row cap (not the dataset, not the
        # saved target) bound the harvest: the scan examined its whole
        # budget while records_saved stayed below
        # max_samples_per_dataset, AND one probe pull confirms at least
        # one more source row existed past the cap. The probe separates a
        # cap that genuinely truncated from a stream that merely ENDED
        # exactly at the budget — the latter scanned everything the
        # dataset had, so "truncated" would be a lie; a probe that raises
        # a non-StopIteration error cannot CONFIRM unexamined rows
        # existed, so it reports not-truncated (the stream failure itself
        # is the louder signal). The probed row is discarded uncounted:
        # rows_scanned counts EXAMINED rows only, and the probe runs
        # BEFORE the bulk stream is closed — a closer-armed stream (e.g. a
        # generator's GeneratorExit) would otherwise answer the probe
        # with a false StopIteration.
        # P1-5: a probe error is no longer swallowed into an apparently
        # untruncated result — StopIteration and the expected read family
        # both mean "not confirmed", but the expected-family error is
        # recorded (sparse payload flag) so the ambiguity stays visible.
        truncated = False
        probe_error: Optional[str] = None
        if scan_cap_reached and saved_count < max_rows:
            try:
                next(bulk_iterator)
                truncated = True
            except StopIteration:
                truncated = False
            except EXPECTED_STREAM_ERROR_TYPES as probe_exc:
                truncated = False
                probe_error = f"{type(probe_exc).__name__}: {str(probe_exc)[:200]}"

        # P1-5: the failing dataset stops HERE — record the failure on
        # THIS dataset only (phase=scan, rows examined so far), keep the
        # previously published staging untouched (no staging write, no
        # purge — the R-2 "last complete contribution survives" rule),
        # and let the category continue with the next dataset. Backoff
        # for the repeated-failure case is the established LOAD_ERROR
        # R-5 matrix.
        if scan_error is not None:
            _close_stream_best_effort(stream)
            del stream, bulk_iterator
            _record(
                "LOAD_ERROR",
                schema_map={
                    **license_note,
                    "phase": "scan",
                    "rows_scanned": rows_scanned,
                    "error_detail": scan_error,
                },
                license=license_value,
            )
            continue

        # R-12 (M-4): the bulk stream is done — close it best-effort too,
        # then drop the references.
        _close_stream_best_effort(stream)
        del stream, bulk_iterator

        # Stage-then-claim (R-2, handoff (a)): durable atomic staging
        # writes FIRST (fsync + os.replace)...
        if pending_records:
            _atomic_write_jsonl(_corpus_staging_path(out_dir, ds_id, sha), pending_records)
        if pending_quarantine:
            _atomic_write_jsonl(_quarantine_staging_path(out_dir, ds_id, sha), pending_quarantine)
            # Iter-3 audit (F2b): the quarantine class records the
            # acquisition evidence of THIS attempt — --revise consults it
            # before letting a revised record inherit the corpus
            # contribution's release eligibility.
            _write_quarantine_provenance(
                out_dir,
                ds_id,
                sha,
                split=record_split,
                config=record_config,
                records_staged=quar_count,
                revision_pinned_preview=item.preview_revision_pinned,
                revision_pinned_bulk=bulk_revision_pinned,
            )
        # P0-1: the per-(dataset, revision) provenance sidecar — the
        # stable evidence location the export gate resolves policy
        # decisions against (resolved revision, stream shape, row
        # locator scheme, scan counts, transformation version). Written
        # atomically next to the staging it describes; purged with the
        # superseded staging by the purge below.
        #
        # Iter-2 audit (F2) — zero-yield retries: the sidecar is written
        # only when THIS attempt staged corpus records, or when no
        # retained evidence exists for this (dataset, revision) at all.
        # A zero-yield retry (every row oversize/duplicate/dropped)
        # therefore never re-describes retained rows: the original
        # sidecar — with its own pin and stream evidence — keeps
        # governing them, so new attempt metadata can never qualify old
        # bytes it does not describe. (The retained evidence may well
        # still BLOCK — e.g. a truthful-unpinned first acquisition stays
        # REVISION_UNPINNED through a pinned retry that stages nothing.)
        retained_staging = _corpus_staging_path(out_dir, ds_id, sha).exists()
        retained_sidecar = _provenance_path(out_dir, ds_id, sha).exists()
        if pending_records or not (retained_staging or retained_sidecar):
            # KAGGLE-2: the additive provider fields ride the bulk open's
            # pin_report (the bulk acquisition produced the staged rows).
            # For the HF provider they are all absent/None and the
            # sidecar payload stays byte-identical to pre-KAGGLE-2.
            _write_staging_provenance(
                out_dir,
                ds_id,
                sha,
                split=record_split,
                config=record_config,
                rows_scanned=rows_scanned,
                records_staged=saved_count,
                quarantined_staged=quar_count,
                truncated=truncated,
                probe_error=probe_error,
                revision_pinned_preview=item.preview_revision_pinned,
                revision_pinned_bulk=bulk_revision_pinned,
                provider=item.provider,
                source_version=bulk_pin_report.get("source_version"),
                source_file=bulk_pin_report.get("source_file"),
                source_checksum=bulk_pin_report.get("source_checksum"),
                source_url=bulk_pin_report.get("source_url"),
                declared_license=license_value,
            )
        # ...then purge this dataset's superseded staging (corpus AND
        # quarantine classes) so compacted output cannot carry
        # stale-version rows; the purge precedes record_result, so the
        # DB only ever commits a version whose staging is consistent...
        # R-16 (carried R-6 audit (a)/R-9): the pre-purge existence
        # probe is taken BEFORE the purge — it gates the
        # version_bump_purged_to_zero precision fix below (a flag that
        # fired on every zero-saved version bump claimed a purge even
        # when there was no previous corpus contribution to purge).
        had_superseded_corpus = _has_superseded_corpus_staging(out_dir, ds_id, sha)
        _purge_superseded_staging(out_dir, ds_id, sha)
        # ...then the presence claims: every claim now has a physical
        # backing record (or the content was never claimed at all).
        # R-5 (carried R-4, adopting claim_category_occurrence's bool
        # return): True only for the FIRST write of that content into the
        # category — the authoritative "nothing new staged" signal for the
        # dup-aware status below (self-presence rewrites re-claim existing
        # rows and return False).
        new_presence_claims = 0
        for rec in pending_records:
            if state_db.claim_category_occurrence(_content_sha256(rec["full_code"]), category, ds_id):
                new_presence_claims += 1

        # R-3 (C-3) + R-5 (carried R-4): an accepted dataset with a non-empty
        # preview that stages zero corpus records must NOT be recorded as
        # HARVESTED — needs_harvest would skip it forever. Zero-yield stays
        # count-capped re-eligible (HARVESTED_EMPTY); a dataset whose ONLY
        # outcome was duplicate skips is healthy (its content is already in
        # the corpus via the first owner) and gets the terminal
        # HARVESTED_DUP_ONLY status instead of wearing the zero-yield cap.
        if saved_count > 0:
            harvest_status = "HARVESTED"
        elif dup_skip_count > 0 and quar_count == 0 and new_presence_claims == 0:
            harvest_status = "HARVESTED_DUP_ONLY"
        else:
            harvest_status = "HARVESTED_EMPTY"
        # R-9 (carried R-2 audit): purge-event visibility. A completed row
        # loop that stages zero corpus records on a CHANGED upstream
        # version means this dataset's superseded-version staging was
        # purged (ratified revise-to-latest policy) — its corpus
        # contribution is now zero (for HARVESTED_DUP_ONLY the content
        # survives via its first owner; this dataset's own staging is
        # gone). The flag rides the recording's schema_json; the manifest
        # copies it onto the dataset entry as version_bump_purged_to_zero.
        # Same-version re-attempts (count-capped re-eligibility) flag
        # nothing: nothing was superseded.
        # R-16 precision (carried R-6 audit (a)/R-9): gated on the
        # PRE-PURGE existence of superseded CORPUS staging
        # (had_superseded_corpus, probed before the purge above) — the
        # flag now reports an actual >0 -> 0 corpus-contribution drop,
        # never a zero-to-zero transition.
        prev_row = state_db.dataset_row(ds_id, category)
        final_payload = {
            **license_note,
            **schema_map,
            "duplicates_skipped": dup_skip_count,
            # R-12 (M-5): scan statistics ride the same schema_json payload
            # (no column/schema-version bump — schema_json is the
            # established per-dataset extension surface; rows_scanned on
            # every row-loop recording, so "records_saved < configured
            # target" is now explainable from the DB alone).
            "rows_scanned": rows_scanned,
            # LIVE-5: the stream choice as INFORMATIONAL schema_json
            # signals (never statuses; the taxonomy stays frozen at 11
            # and they change no re-eligibility semantics) — which
            # split/config the consumed stream exposed. "split" rides
            # every accepted-verdict recording (the loader's canonical
            # default "train" or the fallback actually used); "config"
            # only when a config was chosen, keeping the sparse-flag
            # idiom. They are appended AFTER the verdict merge so a
            # map's own keys can never shadow the recorded choice.
            "split": record_split,
            **({} if record_config is None else {"config": record_config}),
            # KAGGLE-3: Kaggle readers ALWAYS record the foreign-owner
            # duplicate tally ({} when every row was new or self-duplicate,
            # so "0" is explicit); HF readers add nothing, keeping their
            # schema_json payloads byte-identical (D1). Keys are
            # provider_of_dataset_id's bounded output set, sorted.
            **(
                {"duplicate_of_provider": dict(sorted(dup_of_provider.items()))}
                if reader_is_kaggle
                else {}
            ),
        }
        # P0-2/P1-5: sparse informational signals — the source split's
        # ROLE whenever it is not a train-role name (the review flag for
        # splits like `filedata`; the fallback refuses holdout roles
        # outright), and the bounded probe error when the truncation
        # probe itself hit a read failure (still "not truncated", but
        # no longer silently swallowed).
        record_split_role = _source_split_role(record_split)
        if record_split_role != "train":
            final_payload["split_role"] = record_split_role
        if probe_error is not None:
            final_payload["probe_error"] = probe_error
        # R-12 audit finding 12 (R-16): provenance independence — never
        # carry a map-supplied or legacy 'truncated' into a fresh
        # recording; the signal is set only from THIS scan's own probe
        # below. (Canonical parse_schema_map output cannot carry it; the
        # pop makes that a structural guarantee instead of an
        # assumption.)
        final_payload.pop("truncated", None)
        if truncated:
            # Sparse flag, the version_bump_purged_to_zero idiom.
            #
            # INFORMATIONAL ONLY — deliberately NOT a 12th status (the
            # taxonomy is FROZEN at 11 post-R-9; binding auditor
            # directive). Truncation is a property of THIS run's scan
            # against the operator's own cap configuration, so:
            #   - it never changes the recorded status family (a truncated
            #     scan that saved > 0 records is HARVESTED; all-duplicate
            #     is HARVESTED_DUP_ONLY; zero-saved is HARVESTED_EMPTY —
            #     exactly the untruncated decision tree above), and
            #   - it never changes re-eligibility: a truncated HARVESTED
            #     row stays terminal-until-(sha, last_modified)-change,
            #     exactly like every HARVESTED row.
            # Alternative considered and REJECTED: treating truncated
            # like the zero-yield family (re-eligible) would smuggle a
            # 12th behavioral status through the needs_harvest matrix and
            # re-scan every cap-bound dataset on every run forever under
            # an unchanged cap — the exact "retried forever" anti-pattern
            # R-5's backoff state machine exists to kill. Operator
            # recovery paths, both documented: an upstream version change
            # re-enables the dataset under the new cap; or the shared
            # DELETE-row procedure (R-5/R-8/R-16 recovery pattern) makes
            # needs_harvest True again immediately.
            final_payload["truncated"] = True
        # EXEC-1A (stage D): the test-payload census rides this same
        # schema_json extension surface (no column and NO schema-version
        # bump — SCHEMA_VERSION stays 11; schema_json is the established
        # per-dataset extension surface, the R-12 rows_scanned precedent).
        # Provenance independence (R-12 audit finding 12 idiom): never
        # carry a map-supplied or legacy key into a fresh recording — the
        # census is set only from THIS scan's counts below.
        final_payload.pop("test_payload_census", None)
        if sum(payload_census.values()) > 0:
            # SPARSE like truncated (the version_bump_purged_to_zero
            # idiom): present only when this scan normalized at least one
            # record; when present the dict carries ALL FIVE class counts
            # including the explicit zeros (the duplicate_of_provider
            # explicit-zero idiom), written in TEST_PAYLOAD_CLASSES
            # precedence order.
            #
            # INFORMATIONAL ONLY — deliberately NOT a 12th status (the
            # taxonomy is FROZEN at 11 post-R-9; binding auditor
            # directive), and it never changes re-eligibility: it is a
            # measurement of the payload classes among THIS scan's
            # normalized records (absent / io_pairs / executable_code /
            # spec / other), nothing more. No admission, dedup, freshness,
            # status, or needs_harvest decision consults it — the status
            # family and the R-5 matrix above are byte-identical in
            # behavior (E6). Alternative considered and REJECTED: routing
            # records on their payload class (e.g. quarantining
            # executable_code payloads) — that would smuggle behavior
            # through an informational signal and pre-judge the stage-B
            # executor, which does not exist yet.
            final_payload["test_payload_census"] = dict(payload_census)
        # EXEC-1B (stage B): sparse per-dataset execution stats — present
        # ONLY when this category's resolved strategy was io_exec AND at
        # least one io_pairs record was EXECUTED this scan (gate
        # rejections count as attempts: they are io_pairs records the
        # verifier judged). All seven keys always ride with explicit
        # zeros (the duplicate_of_provider / census idiom); rewritten
        # every scan (last-scan semantics, the rows_scanned/truncated
        # precedent). INFORMATIONAL ONLY — deliberately NOT a 12th
        # status (taxonomy frozen at 11), no re-eligibility change, no
        # schema bump (SCHEMA_VERSION stays 11); the ONLY behavioral
        # routing is the strategy's own (bool, reasons) verdict through
        # the existing quarantine seam. Provenance independence (the
        # R-12 audit finding 12 idiom): pop first, never carry a
        # map-supplied or legacy key into a fresh recording.
        final_payload.pop("executed_test_stats", None)
        if io_exec_stats is not None and io_exec_stats.get("records_attempted", 0) > 0:
            final_payload["executed_test_stats"] = dict(io_exec_stats)
        if (
            saved_count == 0
            and prev_row is not None
            and had_superseded_corpus
            and (prev_row.get("sha") != sha or prev_row.get("last_modified") != last_mod)
        ):
            final_payload["version_bump_purged_to_zero"] = True
        # R-9 (carried R-4): the per-dataset duplicate-skip count rides the
        # same payload, giving the manifest's per-dataset entries a
        # per-dataset duplicates_skipped figure (the summary counter stays
        # the category total).
        stored_status = _record(
            harvest_status,
            records_saved=saved_count,
            quarantined=quar_count,
            schema_map=final_payload,
            license=license_value,
        )
        if stored_status == "HARVESTED":
            summary["datasets_harvested"] += 1

    # R-2 (C-2): materialize the split files from the final staging set so
    # they are current the moment harvest_category returns (probe P7 reads
    # them immediately after the re-harvest).
    _compact_category(out_dir, category, state_db, holdout_ratio)

    return summary


# ---------------------------------------------------------------------------
# R-9 (H-5): run hardening, config schema validation, manifest/observability.
#
# Manifest contract (consumer-facing; harvest_manifest.json): the manifest
# is rewritten ATOMICALLY (temp + fsync + os.replace) after EVERY
# attempted category, so it always reflects the completed categories even
# when a later category — or the process itself — dies mid-run. Top-level
# keys, in stable construction order (insertion order is deterministic;
# no sort_keys needed):
#   run                     header: generated_at (run start, UTC ISO),
#                           config (path exactly as passed), category_scope
#                           (resolved target list), mode ("harvest" |
#                           "revise", R-6), harvester_version,
#                           state_schema_version, categories_failed,
#                           workers / llm_timeout (harvest mode only, R-14 —
#                           the effective parallelism settings of the run;
#                           --revise is single-threaded by design and
#                           records neither)
#   categories              per-category summaries (the harvest_category
#                           return dicts, new R-9 counters included; in
#                           revise mode, the revise_category summaries —
#                           revised_records / revision_failed /
#                           quarantine_remaining, R-6); a
#                           FAILED category contributes
#                           {"category": ..., "error": "<Type>: <msg>"}
#                           (bounded to 500 chars) instead of a summary
#   datasets                per-dataset entries (see
#                           _category_manifest_entries) for every
#                           attempted category, read from the state DB
#                           after each category — the latest recorded
#                           state per dataset, so entries for datasets
#                           recorded before a mid-category crash are
#                           included, and skipped datasets show their
#                           last-known state
#   retention_policy       family-scoped corpus retention truth (string)
#   records_saved_semantics  per-status meaning of records_saved (string)
#
# Per-record license stamping (carried R-8 audit "weigh and decide"):
# DECIDED AGAINST (documented, auditor to ratify). License is a
# dataset-REVISION property: it is already recorded on every state-DB row
# (R-8 `license` column) and on every manifest per-dataset entry (this
# task), and every record carries source_dataset + sha, so the license of
# any corpus line is always joinable without duplicating a per-dataset
# constant onto every record. Stamping it per record would churn the
# record schema (and its pinned-test surface across the R-2/R-4 suites)
# for zero additional auditability. Revisit at R-6's revised-record
# shape or R-16 if standalone-slice compliance checks need records to be
# fully self-describing.
# ---------------------------------------------------------------------------


# ---------------------------------------------------------------------------
# R-11 (M-2): the machine-readable config schema — every key the code
# READS. One source of truth for validate_config's unknown-key guard AND
# for the shipped-categories.yaml read-coverage pin in
# tests/test_remediation_r11.py (the task's grep acceptance, made a
# permanent regression test). Add a key here ONLY together with the
# code that reads it: the r11 test fails if a registry key goes
# unread (dead entry) or a yaml key misses from the registry (dead
# config — the M-2 failure mode this task closes).
# ---------------------------------------------------------------------------
CONFIG_TOP_LEVEL_KEYS = frozenset({"harvester", "categories"})
CONFIG_HARVESTER_KEYS = frozenset(
    {
        "top_k",
        "max_samples_per_dataset",
        "eval_holdout_ratio",
        "output_dir",
        "state_db",
        "license_allowlist",
        "license_missing_policy",
        "train_split_aliases",
        "heldout_source_splits",
        "local_llm",
    }
)
CONFIG_LOCAL_LLM_KEYS = frozenset({"model", "base_url", "api_key"})
CONFIG_CATEGORY_KEYS = frozenset({"search_query", "modality", "seq_len", "verifier"})

# Bounded config-error discipline (the M-6 idiom): yaml values are
# untrusted content, so no error line may embed an unbounded repr, and
# a pathological config cannot balloon the message — the first
# violations are reported exactly, the rest are counted.
_CONFIG_ERROR_MAX_ITEMS = 30
_CONFIG_VALUE_REPR_MAX_CHARS = 100


def _bounded_repr(value: Any) -> str:
    """repr(value) truncated to _CONFIG_VALUE_REPR_MAX_CHARS (bounded error lines)."""
    text = repr(value)
    if len(text) > _CONFIG_VALUE_REPR_MAX_CHARS:
        text = text[:_CONFIG_VALUE_REPR_MAX_CHARS] + "...[truncated]"
    return text


def _unknown_keys_message(where: str, extra: Iterable[Any], allowed: Iterable[str]) -> str:
    """
    One bounded error line for unknown config keys: names the scope
    (`where`), the offending key(s), and the allowed set. Every key
    is stringified with repr BEFORE the sort and the join (iter-2,
    F1): PyYAML (YAML 1.1) turns plain operator typos into non-string
    keys (`no:` -> False, `1:` -> 1, `~:` -> None), and joining RAW
    keys crashed this very error path with a bare TypeError instead
    of the promised ConfigError. repr'd keys keep the sort total for
    any key type and the join str-only, and the quoting/escaping
    keeps the line a single bounded line even for a key with embedded
    newlines or a string key indistinguishable from a non-string one.
    """
    listed = ", ".join(sorted((repr(k) for k in extra), key=repr))
    if len(listed) > _CONFIG_VALUE_REPR_MAX_CHARS:
        listed = listed[:_CONFIG_VALUE_REPR_MAX_CHARS] + "...[truncated]"
    return f"unknown {where} key(s): {listed} (allowed: {', '.join(sorted(allowed))})"


def _verifier_names() -> str:
    """Stable bounded list of accepted `verifier` spellings for error messages."""
    return ", ".join(sorted(VERIFIER_STRATEGIES))


class ConfigError(Exception):
    """Raised when categories.yaml fails R-9 schema validation."""


def validate_config(cfg: Any) -> Dict[str, Any]:
    """
    R-9 schema validation for categories.yaml, FULL schema since R-11:
    required keys with types, optional keys with types AND values,
    unknown keys rejected at every level, and every error naming the
    exact key path ('harvester.top_k', 'categories.physics.verifier',
    ...). All violations are collected into ONE bulleted ConfigError —
    capped at _CONFIG_ERROR_MAX_ITEMS lines with a suppression count,
    and every embedded value repr bounded — so an operator fixes
    everything in a single pass without the message itself becoming
    untrusted-content bloat. Returns cfg unchanged on success.

    Decisions recorded by R-11 (M-2: every config key is now read by
    code — the CONFIG_* registries above are the machine-readable
    schema, and the shipped-categories.yaml read-coverage pin lives in
    tests/test_remediation_r11.py):
    - `seq_len` / `verifier` are OPTIONAL WITH DOCUMENTED DEFAULTS, not
      required: an ABSENT seq_len defaults to DEFAULT_SEQ_LEN = 300 ->
      budget 1200, the pre-R-11 record budget (see derive_max_chars) —
      parity for KEYLESS configs only; the SHIPPED categories.yaml
      carries `seq_len: 256` on all seven categories -> budget 1024,
      which DROPS targets of 1025-1200 chars the old 1200 budget kept
      (a deliberate corpus-shape tightening); an absent verifier keeps
      the category's FRESHNESS_STRATEGIES default.
      PRESENT values are strictly checked: seq_len a positive int;
      verifier exactly one of the VERIFIER_STRATEGIES spellings — an
      unknown value is a loud error listing the accepted set, never a
      silent fallback (internal strategy names like "python_ast" are
      deliberately NOT accepted spellings).
    - Unknown keys are ERRORS (top-level, harvester, local_llm,
      per-category): the M-2 recurrence guard. Pre-R-11 a typo'd key
      ('seq_lent') sat silently inert while the operator believed it
      was tuned; from R-11 the same typo fails loudly naming the key
      and the allowed set.
    - The license pair is DEFAULT-BOTH (the carried R-9 asymmetry —
      required license_missing_policy vs optional license_allowlist —
      is unified by this task): a MISSING key of either name is valid
      and harvest_category falls back to the module defaults, the
      single default source (DEFAULT_LICENSE_ALLOWLIST /
      DEFAULT_LICENSE_MISSING_POLICY; the shipped categories.yaml
      mirrors them, pinned equal by tests). A PRESENT key is checked;
      an explicitly EMPTY license_allowlist stays a hard ConfigError —
      a present-but-empty value must not silently widen to the
      permissive default (R-8 audit directive).
    """
    errors: List[str] = []

    if not isinstance(cfg, dict):
        raise ConfigError("config root must be a mapping with 'harvester' and 'categories' keys")

    extra_top = set(cfg) - CONFIG_TOP_LEVEL_KEYS
    if extra_top:
        errors.append(_unknown_keys_message("top-level", extra_top, CONFIG_TOP_LEVEL_KEYS))

    global_cfg = cfg.get("harvester")
    if not isinstance(global_cfg, dict):
        raise ConfigError("missing required key 'harvester' (a mapping with top_k, output_dir, state_db, ...)")

    extra_harvester = set(global_cfg) - CONFIG_HARVESTER_KEYS
    if extra_harvester:
        errors.append(_unknown_keys_message("'harvester'", extra_harvester, CONFIG_HARVESTER_KEYS))

    def _require_str(container: Dict[str, Any], key: str, path: str) -> None:
        if key not in container:
            errors.append(f"missing required key '{path}'")
        elif not isinstance(container[key], str) or not container[key].strip():
            errors.append(f"'{path}' must be a non-empty string, got {_bounded_repr(container[key])}")

    def _require_positive_int(container: Dict[str, Any], key: str, path: str) -> None:
        if key not in container:
            errors.append(f"missing required key '{path}'")
        else:
            value = container[key]
            # bool is an int subclass: True is not a valid count.
            if isinstance(value, bool) or not isinstance(value, int) or value < 1:
                errors.append(f"'{path}' must be a positive integer, got {_bounded_repr(value)}")

    _require_positive_int(global_cfg, "top_k", "harvester.top_k")
    _require_positive_int(global_cfg, "max_samples_per_dataset", "harvester.max_samples_per_dataset")

    if "eval_holdout_ratio" not in global_cfg:
        errors.append("missing required key 'harvester.eval_holdout_ratio'")
    else:
        ratio = global_cfg["eval_holdout_ratio"]
        if isinstance(ratio, bool) or not isinstance(ratio, (int, float)) or not (0 <= ratio <= 1):
            errors.append(
                f"'harvester.eval_holdout_ratio' must be a number in [0, 1], got {_bounded_repr(ratio)}"
            )

    _require_str(global_cfg, "output_dir", "harvester.output_dir")
    _require_str(global_cfg, "state_db", "harvester.state_db")

    llm_cfg = global_cfg.get("local_llm")
    if not isinstance(llm_cfg, dict):
        errors.append(
            "'harvester.local_llm' must be a mapping with model/base_url/api_key, got "
            + _bounded_repr(llm_cfg)
        )
    else:
        extra_llm = set(llm_cfg) - CONFIG_LOCAL_LLM_KEYS
        if extra_llm:
            errors.append(
                _unknown_keys_message("'harvester.local_llm'", extra_llm, CONFIG_LOCAL_LLM_KEYS)
            )
        _require_str(llm_cfg, "model", "harvester.local_llm.model")
        _require_str(llm_cfg, "base_url", "harvester.local_llm.base_url")
        # api_key may legitimately be an empty string (keyless local
        # endpoints): type-check only.
        if "api_key" not in llm_cfg:
            errors.append("missing required key 'harvester.local_llm.api_key'")
        elif not isinstance(llm_cfg["api_key"], str):
            errors.append(
                f"'harvester.local_llm.api_key' must be a string, got {_bounded_repr(llm_cfg['api_key'])}"
            )

    # DEFAULT-BOTH license keys (carried R-9 directive, unified by
    # R-11 — previously license_missing_policy was REQUIRED while
    # license_allowlist was optional): a MISSING key of either name is
    # valid; harvest_category falls back to the module default.
    if "license_missing_policy" in global_cfg:
        policy = global_cfg["license_missing_policy"]
        if not isinstance(policy, str) or policy.strip().lower() not in ("allow", "block"):
            errors.append(
                f"'harvester.license_missing_policy' must be \"allow\" or \"block\","
                f" got {_bounded_repr(policy)}"
            )

    if "license_allowlist" in global_cfg:
        raw_allowlist = global_cfg["license_allowlist"]
        empty_msg = (
            "'harvester.license_allowlist' is explicitly empty — a MISSING key falls back"
            " to the permissive default allowlist, but an explicitly empty one is a config"
            " error (no silent widening; R-8 audit directive)"
        )
        if isinstance(raw_allowlist, str):
            if not raw_allowlist.strip():
                errors.append(empty_msg)
        elif isinstance(raw_allowlist, (list, tuple)):
            if not raw_allowlist:
                errors.append(empty_msg)
            else:
                for idx, item in enumerate(raw_allowlist):
                    if not isinstance(item, str) or not item.strip():
                        errors.append(
                            f"'harvester.license_allowlist[{idx}]' must be a non-empty"
                            f" string pattern, got {_bounded_repr(item)}"
                        )
        else:
            errors.append(
                "'harvester.license_allowlist' must be a string pattern or a list of"
                f" string patterns, got {type(raw_allowlist).__name__}"
            )

    # P0-2 (DEFAULT-BOTH, same shape as the license pair): the split-role
    # policy keys. MISSING -> the module defaults (SPLIT_ROLE_POLICY);
    # PRESENT values must be non-empty string lists.
    for _key in ("train_split_aliases", "heldout_source_splits"):
        if _key in global_cfg:
            raw_value = global_cfg[_key]
            if isinstance(raw_value, str):
                raw_value = [raw_value]
            if not isinstance(raw_value, (list, tuple)) or not all(
                isinstance(item, str) and item.strip() for item in raw_value
            ):
                errors.append(
                    f"'harvester.{_key}' must be a non-empty-string list, got"
                    f" {_bounded_repr(global_cfg[_key])}"
                )

    categories = cfg.get("categories")
    if not isinstance(categories, dict) or not categories:
        errors.append(
            "'categories' must be a non-empty mapping of category name ->"
            " {search_query, modality}"
        )
    else:
        for cat, entry in categories.items():
            # R-16 (carried R-11 A-1 record; R-15 audit (f) DECISION:
            # implement): category NAMES are type-checked. PyYAML
            # (YAML 1.1) turns plain operator keys into non-strings
            # ('no:' -> False, '1:' -> 1, '~:' -> None); such a config
            # previously validated fine and blew up later at run()'s
            # "', '.join(categories)" with a bare TypeError (the
            # current-surface pin in tests/test_remediation_r15.py
            # flipped to this ConfigError contract in the same change).
            # The entry is still validated below under a repr'd path
            # label so one bad name reports every defect in one pass.
            if not isinstance(cat, str) or not cat.strip():
                errors.append(
                    f"category name must be a non-empty string, got {_bounded_repr(cat)}"
                    " (YAML 1.1 parses bare 'no:'/'1:'/'~:' keys as"
                    " False/1/None — quote the name if you meant it literally)"
                )
            path = f"categories.{cat!r}" if not isinstance(cat, str) else f"categories.{cat}"
            if not isinstance(entry, dict):
                errors.append(
                    f"'{path}' must be a mapping with search_query/modality,"
                    f" got {_bounded_repr(entry)}"
                )
                continue
            _require_str(entry, "search_query", f"{path}.search_query")
            _require_str(entry, "modality", f"{path}.modality")
            # R-11 (M-2): the formerly-dead keys are now wired, so the
            # FULL per-category schema is enforced — unknown keys are
            # rejected (typo'd keys can no longer sit silently inert)
            # and present seq_len/verifier values are checked.
            extra_cat = set(entry) - CONFIG_CATEGORY_KEYS
            if extra_cat:
                errors.append(_unknown_keys_message(f"'{path}'", extra_cat, CONFIG_CATEGORY_KEYS))
            if "seq_len" in entry:
                value = entry["seq_len"]
                if isinstance(value, bool) or not isinstance(value, int) or value < 1:
                    errors.append(
                        f"'{path}.seq_len' must be a positive integer, got {_bounded_repr(value)}"
                    )
            if "verifier" in entry:
                value = entry["verifier"]
                if not isinstance(value, str) or value not in VERIFIER_STRATEGIES:
                    errors.append(
                        f"'{path}.verifier' must be one of ({_verifier_names()}),"
                        f" got {_bounded_repr(value)}"
                    )

    if errors:
        shown = errors[:_CONFIG_ERROR_MAX_ITEMS]
        message = "invalid categories.yaml structure:\n  - " + "\n  - ".join(shown)
        if len(errors) > len(shown):
            message += (
                f"\n  - (+{len(errors) - len(shown)} more violations suppressed;"
                " fix the listed ones and re-run)"
            )
        raise ConfigError(message)
    return cfg


_RETENTION_POLICY_NOTE = (
    "Corpus retention is family-scoped, not universal (canonical contract: the"
    " status-taxonomy block in gemma_dataset_harvester.py). A dataset's"
    " previous-version staging is RETAINED when its latest recording never"
    " reached the row loop: LOAD_ERROR, GEMMA_ERROR, EMPTY_DATASET,"
    " SCHEMA_INVALID (both pre-loop validation sites), REJECTED_BY_GEMMA,"
    " LICENSE_BLOCKED — and across the ERROR_EXHAUSTED dead-letter (the"
    " transient family never completes a row loop). The previous version is"
    " PURGED when a row loop completes having staged zero corpus records:"
    " HARVESTED_EMPTY (ratified R-2 revise-to-latest policy; a fortiori"
    " YIELD_EXHAUSTED), and HARVESTED_DUP_ONLY after a version bump whose rows"
    " are all owned by other datasets (the content survives via its first"
    " owner; this dataset's own staging is gone). Entries carrying"
    " version_bump_purged_to_zero=true are such purge events from this run."
)

_SCAN_SEMANTICS_NOTE = (
    "rows_scanned = source rows EXAMINED by the dataset's latest bulk"
    " scan (rows dropped as unmapped/oversize/duplicate included; 0 for"
    " pre-row-loop recordings and pre-R-12 rows). truncated = the"
    " sparse INFORMATIONAL signal that the scan cap — 2 ×"
    " max_samples_per_dataset + preview rows, NOT the dataset — bound"
    " the harvest below max_samples_per_dataset with unexamined rows"
    " confirmed left in the stream; it is never a status (taxonomy"
    " frozen at 11) and never changes re-eligibility. On --revise"
    " reintegration re-recordings, rows_scanned/truncated deliberately"
    " PERSIST from the dataset's last harvest scan (they describe that"
    " scan, a property the revision does not alter), while"
    " version_bump_purged_to_zero is CLEARED — the reintegration's"
    " HARVESTED re-record has records_saved > 0, so the dataset's"
    " corpus contribution is no longer zero."
)

_RECORDS_SAVED_NOTE = (
    "records_saved = records of this dataset PRESENT IN THE CORPUS for its"
    " recorded revision (ratified semantics): > 0 only for HARVESTED"
    " (including idempotent self-presence rewrites that re-stage surviving"
    " content after a version bump); 0 for HARVESTED_DUP_ONLY (every yielded"
    " record was an exact duplicate of content already owned in this"
    " category); 0 for every failure/policy recording — REJECTED_BY_GEMMA,"
    " LICENSE_BLOCKED, GEMMA_ERROR, LOAD_ERROR, EMPTY_DATASET, SCHEMA_INVALID,"
    " HARVESTED_EMPTY, YIELD_EXHAUSTED, ERROR_EXHAUSTED — EVEN WHEN the"
    " corpus still physically holds that dataset's previous-version rows"
    " (see retention_policy). train_rows/eval_rows in the category summaries"
    " count only NEW rows staged this run; records_saved does not."
)

_QUARANTINE_SEMANTICS_NOTE = (
    "quarantined = this dataset's per-dataset freshness-failure EVENTS,"
    " summed in the category summary (each quarantined record counts once"
    " per dataset pass that produced it). The materialized quarantine.jsonl"
    " is the R-6 WORK QUEUE, not the event ledger: _compact_category dedups"
    " it by sha256(full_code) (first owner wins), so its line count can be"
    " lower than the summed counter — the counter is NOT queue depth."
    " LIVE-2 anchor: 6,680 quarantine events across the two production"
    " passes compacted to 4,745 unique records in quarantine.jsonl."
)


def _category_manifest_entries(state_db: HarvesterStateDB, category: str) -> List[Dict[str, Any]]:
    """
    Per-dataset manifest entries for one category (R-9), read from the state
    DB (read-only; category_rows is ordered by dataset_id, so the manifest
    is stable). Each entry, in fixed key order: dataset_id, category,
    rank_source, sha, last_modified, status, records_saved, quarantined,
    duplicates_skipped, rows_scanned, license, updated_at — plus the sparse
    event flags version_bump_purged_to_zero / revised_records / truncated
    when the recording's schema_json carries them, and the sparse KAGGLE-3
    duplicate_of_provider tally ({owner provider: rows of THIS dataset
    skipped as duplicates of that provider's content}; present only when
    the payload carries a non-empty mapping — Kaggle readers only), and
    the sparse EXEC-1A test_payload_census ({payload class: records of
    THIS dataset's latest bulk scan classified absent / io_pairs /
    executable_code / spec / other}, explicit zeros included; present
    only when the payload carries the key — a scan that normalized at
    least one record — and INFORMATIONAL ONLY like truncated, never a
    status and never a routing signal), and the sparse EXEC-1B
    executed_test_stats ({stat: figure} over io_pairs records THIS
    dataset's latest bulk scan EXECUTED under the opt-in io_exec
    verifier — records_attempted / records_passed / records_failed /
    pairs_total / pairs_matched / gate_rejections / timeouts, explicit
    zeros included; present only when the payload carries the key, fixed
    end position, INFORMATIONAL ONLY like the census).

    license is listed for HARVESTED / HARVESTED_DUP_ONLY rows AND for
    LICENSE_BLOCKED rows (carried R-8 audit directive: policy decisions must
    be auditable); it is null when discovery could not supply one.
    duplicates_skipped is the per-dataset count stored on the dataset's
    LATEST recording (this run for touched datasets, the last harvest for
    skipped ones, 0 for pre-R-9 rows) — the category summaries carry the
    run total. rows_scanned (R-12, M-5) is the bulk-scan examined-row count
    of the LATEST recording (0 for pre-R-12 rows and for recordings that
    never reached a row loop); truncated is the sparse INFORMATIONAL
    signal that the scan cap — not the dataset — bound the harvest below
    max_samples_per_dataset (never a status; the taxonomy is frozen at
    11). A corrupt/torn schema_json degrades to defaults (0 / no
    flag) rather than failing the manifest write.
    """
    entries: List[Dict[str, Any]] = []
    for row in state_db.category_rows(category):
        payload: Dict[str, Any] = {}
        raw = row.get("schema_json")
        if isinstance(raw, str) and raw.strip():
            try:
                loaded = json.loads(raw)
                if isinstance(loaded, dict):
                    payload = loaded
            except json.JSONDecodeError:
                payload = {}
        dup_count = payload.get("duplicates_skipped", 0)
        if isinstance(dup_count, bool) or not isinstance(dup_count, int):
            dup_count = 0
        # R-12 (M-5): same defensive-coercion idiom as duplicates_skipped.
        scanned_count = payload.get("rows_scanned", 0)
        if isinstance(scanned_count, bool) or not isinstance(scanned_count, int):
            scanned_count = 0
        entry = {
            "dataset_id": row["dataset_id"],
            "category": row["category"],
            "rank_source": row["rank_source"],
            "sha": row["sha"],
            "last_modified": row["last_modified"],
            "status": row["status"],
            "records_saved": row["records_saved"],
            "quarantined": row["quarantined"],
            "duplicates_skipped": dup_count,
            # R-12 (M-5): examined source rows of the recording's bulk scan
            # (0 for pre-R-12 rows / pre-row-loop recordings).
            "rows_scanned": scanned_count,
            "license": row["license"],
            "updated_at": row["updated_at"],
        }
        if payload.get("version_bump_purged_to_zero"):
            entry["version_bump_purged_to_zero"] = True
        # R-6 sparse event flag (same idiom as version_bump_purged_to_zero):
        # a revise pass reintegrated records for this dataset this run;
        # the payload figure is per-dataset, the category summary carries
        # the run total.
        revised_n = payload.get("revised_records")
        if isinstance(revised_n, int) and not isinstance(revised_n, bool) and revised_n > 0:
            entry["revised_records"] = revised_n
        # R-12 (M-5): sparse INFORMATIONAL truncation signal (never a
        # status — taxonomy frozen at 11 post-R-9): the scan cap bound the
        # harvest below max_samples_per_dataset with unexamined rows left
        # in the stream.
        if payload.get("truncated") is True:
            entry["truncated"] = True
        # KAGGLE-3: sparse per-dataset duplicate-of-provider tally (Kaggle
        # readers only; present when the recording's schema_json carries a
        # non-empty {provider: skipped-row-count} mapping). Same defensive
        # coercion idiom as duplicates_skipped: a corrupt or foreign
        # payload degrades to an absent flag, never a manifest failure.
        raw_tally = payload.get("duplicate_of_provider")
        if isinstance(raw_tally, dict) and raw_tally:
            tally = {
                str(provider): int(count)
                for provider, count in sorted(raw_tally.items())
                if isinstance(count, int) and not isinstance(count, bool) and count > 0
            }
            if tally:
                entry["duplicate_of_provider"] = tally
        # EXEC-1A (stage D): sparse per-dataset test-payload census
        # surfacing — present exactly when the recording's schema_json
        # carries the key (the duplicate_of_provider surfacing precedent).
        # Same defensive-coercion idiom as duplicates_skipped: a corrupt
        # or foreign payload degrades to an absent flag, never a manifest
        # failure (bool is not a count; a negative count is not a
        # measurement). Unlike the positive-count-only tally filter, the
        # census's EXPLICIT ZEROS are meaningful measurements and always
        # survive — the five-key dict rides through whole.
        raw_census = payload.get("test_payload_census")
        if isinstance(raw_census, dict) and raw_census:
            census_counts = {
                str(key): int(count)
                for key, count in raw_census.items()
                if isinstance(count, int)
                and not isinstance(count, bool)
                and count >= 0
            }
            if census_counts:
                entry["test_payload_census"] = census_counts
        # EXEC-1B (stage B): sparse per-dataset execution stats surfacing
        # — present exactly when the recording's schema_json carries the
        # key (the census surfacing precedent, fixed end position after
        # test_payload_census). Same defensive-coercion idiom: a corrupt
        # or foreign payload degrades to an absent flag, never a manifest
        # failure; the seven keys' EXPLICIT ZEROS are meaningful
        # measurements and always survive. INFORMATIONAL ONLY like the
        # census — never a status, never a routing signal.
        raw_stats = payload.get("executed_test_stats")
        if isinstance(raw_stats, dict) and raw_stats:
            stats_counts = {
                str(key): int(count)
                for key, count in raw_stats.items()
                if isinstance(count, int)
                and not isinstance(count, bool)
                and count >= 0
            }
            if stats_counts:
                entry["executed_test_stats"] = stats_counts
        entries.append(entry)
    return entries


# ---------------------------------------------------------------------------
# R-16 (L-8): run lockfile + operator recovery surface.
#
# LOCKFILE. Two simultaneous run() instances interleaving staging writes
# and SQLite commits was the audit's L-8 finding; the R-14 threads work
# deliberately left the multi-PROCESS case here. The lock is a plain
# O_CREAT|O_EXCL file next to the state DB (same volume, same lifecycle
# as the data it guards): acquire once per run()-entry — harvest AND
# --revise share it (both modes write the same staging tree + state DB,
# the carried R-6 ruling), release in the run()'s finally. A second
# instance that finds the lock logs ONE clear line naming the holder
# (pid, mode, start time) and the lock path, and exits with code 2
# WITHOUT doing any work. Scope, stated honestly: the lock serializes
# runs that share the CONFIGURED state DB — the pairing the R-2 layout
# contract assumes (one output_dir <-> one state_db, as the shipped
# yaml carries). Two configs pointing DIFFERENT state DBs at the SAME
# output_dir would not see each other's lock; that is a misconfiguration
# under the layout contract, not a supported deployment.
#
# STALE-LOCK RECOVERY, chosen and documented: PID liveness probing is
# NOT reliably implementable stdlib-cross-platform (os.kill(pid, 0) on
# Windows sends a real CTRL_C_EVENT — signal 0 is CTRL_C_EVENT there —
# which would interrupt the holder's console group instead of probing
# it; OpenProcess via ctypes is heavier than the problem). The policy
# is therefore AGE-based: a lock older than RUN_LOCK_STALE_AFTER_SECONDS
# (7 days — no healthy harvest runs that long) is replaced under a
# logged warning, and --unlock force-removes any lock (operator's call,
# including on a live one) before the run starts.
# ---------------------------------------------------------------------------
RUN_LOCK_STALE_AFTER_SECONDS = 7 * 24 * 3600
# Exit code for "the run lock is held" — distinct from 1 (a category
# failed) so scripts can tell "did not run at all" from "ran, partially".
RUN_EXIT_LOCKED = 2
# P0-3: exit code for "the strict export gate blocked the export" — at
# least one contributor lacks a resolving policy decision (or carries a
# provenance violation). Distinct from 1 so release automation can tell
# "the corpus needs license review" from "a category run failed".
RUN_EXIT_EXPORT_BLOCKED = 3


def _run_lock_path(global_cfg: Dict[str, Any]) -> Path:
    """Lock file location: <state_db>.lock, beside the DB it guards."""
    db_path = Path(global_cfg["state_db"])
    return db_path.with_name(db_path.name + ".lock")


def _read_run_lock(path: Path) -> Dict[str, Any]:
    """Tolerant lock-content read; {} on missing/garbage (diagnostic only)."""
    try:
        loaded = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return {}
    return loaded if isinstance(loaded, dict) else {}


def _acquire_run_lock(path: Path, mode: str) -> bool:
    """
    Creates the run lock atomically. True = acquired (caller MUST
    release via _release_run_lock in a finally); False = held by
    another run (the clear refusal line is already logged).
    """
    path.parent.mkdir(parents=True, exist_ok=True)
    if path.exists():
        try:
            age_seconds = datetime.now(timezone.utc).timestamp() - path.stat().st_mtime
        except OSError:
            age_seconds = 0.0
        if age_seconds > RUN_LOCK_STALE_AFTER_SECONDS:
            holder = _read_run_lock(path)
            LOG.warning(
                f"replacing run lock older than"
                f" {RUN_LOCK_STALE_AFTER_SECONDS // 3600}h"
                f" (age {age_seconds / 3600:.1f}h, holder pid"
                f" {holder.get('pid', '?')}): {path}"
            )
            try:
                path.unlink()
            except FileNotFoundError:
                pass
    try:
        fd = os.open(str(path), os.O_CREAT | os.O_EXCL | os.O_WRONLY)
    except FileExistsError:
        holder = _read_run_lock(path)
        LOG.error(
            f"another harvester run holds the lock"
            f" (mode {holder.get('mode', '?')}, pid {holder.get('pid', '?')},"
            f" started {holder.get('started_at', '?')}); lock file: {path}."
            f" If no such run is alive, delete the file or rerun with --unlock."
            f" This instance exits without doing any work."
        )
        return False
    with os.fdopen(fd, "w", encoding="utf-8") as fh:
        json.dump(
            {
                "pid": os.getpid(),
                "started_at": datetime.now(timezone.utc).isoformat(),
                "mode": mode,
            },
            fh,
        )
        fh.flush()
        os.fsync(fh.fileno())
    return True


def _release_run_lock(path: Path) -> None:
    """Removes the run lock; a missing file is fine (external --unlock)."""
    try:
        path.unlink()
    except FileNotFoundError:
        pass


# ---------------------------------------------------------------------------
# R-16 operator recovery (carried R-3/R-5/R-8/R-13): the DELETE-row /
# cache-row levers the taxonomy block documents, as one-command CLI
# actions. All are offline state-DB operations (no Hub, no LLM) and all
# acquire the run lock — they mutate the same DB a live run would.
# DEAD-LETTER ROWS: YIELD_EXHAUSTED / ERROR_EXHAUSTED / EMPTY_DATASET /
# LICENSE_BLOCKED rows are skipped until the upstream version changes;
# --recover deletes the row(s) so needs_harvest returns True again
# (deleting a row never deletes staging — recovery is idempotent and
# never loses corpus content; the next harvest re-runs the dataset,
# rewrites the current version's staging, and compaction rebuilds the
# corpus from staging). CACHE ROWS: --clear-schema-cache deletes
# schema_map_cache rows (the only way to force a re-judge of a sticky
# cached verdict, rejections included); --no-schema-cache bypasses
# cache READS for one harvest run while still STORING fresh verdicts
# (healing any poisoned row). The optional license BACKFILL for pre-R-8
# NULL rows is deliberately NOT a CLI action: it would need live Hub
# round-trips per row (expand=cardData) that this offline surface
# cannot test; the column populates naturally on each row's next
# re-recording (see _ensure_license_column), which is the documented
# recovery path.
# ---------------------------------------------------------------------------
_RECOVERY_DEAD_LETTER_STATUSES = (
    "YIELD_EXHAUSTED",
    "ERROR_EXHAUSTED",
    "EMPTY_DATASET",
    "LICENSE_BLOCKED",
)


def _recovery_delete_dataset_rows(state_db: HarvesterStateDB, dataset_id: str, categories: List[str]) -> int:
    """--recover: delete the dataset's state rows (idempotent); returns rows deleted."""
    deleted = 0
    for cat in categories:
        cur = state_db.conn.execute(
            "DELETE FROM harvested_datasets WHERE dataset_id=? AND category=?",
            (dataset_id, cat),
        )
        deleted += cur.rowcount
    state_db.conn.commit()
    return deleted


def _recovery_clear_schema_cache(
    state_db: HarvesterStateDB, categories: List[str], dataset_id: Optional[str]
) -> int:
    """--clear-schema-cache: delete cached schema-map rows; returns rows deleted."""
    deleted = 0
    for cat in categories:
        if dataset_id is None:
            cur = state_db.conn.execute("DELETE FROM schema_map_cache WHERE category=?", (cat,))
        else:
            cur = state_db.conn.execute(
                "DELETE FROM schema_map_cache WHERE category=? AND dataset_id=?",
                (cat, dataset_id),
            )
        deleted += cur.rowcount
    state_db.conn.commit()
    return deleted


# ---------------------------------------------------------------------------
# TOMB-1 (CA CONTRACT §9a, owner decision 2026-12-10) — THE REQUEST
# TOMBSTONE. "The harvester knows only that it received a request, and
# forgets it once the Corpus Architect clears the work." The
# request_tombstones table (schema v11, exactly two columns) is the whole
# harvester-side state; every other facet of a request (ask, handoff,
# protocol, verdict, outcome) lives in the Corpus Architect. Three
# operator levers, in the recovery family (offline, state-DB only):
#   --open-request REQUEST_ID   record the tombstone (idempotent: a
#     re-open preserves the original opened_at);
#   --clear-request REQUEST_ID  delete it (absent id = 0-row no-op);
#   --list-requests             read-only inventory (open ids sorted,
#     with opened_at).
# Both write levers are lock-guarded under the shared "recovery" mode
# (held run lock -> RUN_EXIT_LOCKED, nothing written) exactly like
# --recover; the list lever is read-only and deliberately works while a
# run holds the lock. Request ids are validated against the CA schema
# pattern BEFORE any lock/DB work (a malformed id creates no DB file).
# The levers never touch dataset state rows, staging, the ledgers or the
# materialized views — per-dataset harvest state is not request state.
#
# ID-LOCKSTEP-1 (TOMB-1 auditor finding 1, owner direction 2026-12-12):
# validation below is re.fullmatch, NOT re.match. Python's `$` inside
# re.match accepts a single trailing newline, so "REQ-2026-12-12-001\n"
# and the plain id were DISTINCT stored rows - a plain-id clear stranded
# the newline row. fullmatch anchors both ends (the `$` stays in the
# pattern as the SHARED CONTRACT STRING, byte-identical to the CA schema
# pattern, redundant under fullmatch but kept for the lockstep). A
# newline-carrying id is now loudly rejected before any lock/DB work, so
# no stranded newline tombstone row is possible.
# ---------------------------------------------------------------------------
_REQUEST_ID_PATTERN = r"^REQ-[0-9]{4}-[0-9]{2}-[0-9]{2}-[0-9]{3}$"
_REQUEST_ID_RE = re.compile(_REQUEST_ID_PATTERN)


def _validate_request_id(flag: str, value: str) -> str:
    """T3: reject a request id that does not match the CA schema pattern
    exactly (bounded single-line message, raised before any lock/DB
    work). ID-LOCKSTEP-1: fullmatch, not match - a trailing newline or
    any partial match is a malformed id (TOMB-1 finding 1 hazard: under
    .match a "REQ-...\\n" id opened a tombstone row distinct from the
    plain id that a plain-id clear could never remove). Returns the id
    unchanged when valid."""
    if not _REQUEST_ID_RE.fullmatch(value):
        raise ValueError(
            f'{flag}: "{value}" is not a valid request id - expected the '
            f"Corpus Architect pattern {_REQUEST_ID_PATTERN} "
            "(REQ-YYYY-MM-DD-NNN)"
        )
    return value


# ---------------------------------------------------------------------------
# LEVER-GUARD-1 (TOMB-1 auditor finding 2, owner direction 2026-12-12):
# the one-action lever guard. run()'s action branches return or fall
# through, so a second action lever used to be silently DROPPED
# (--open-request X --defer-source org/x -> the defer never ran) or
# silently COMPOSED (--open-request X --clear-request Y -> both fired in
# the recovery block); harvest-mode knobs and dead scoping/input
# modifiers were silently ignored with action levers. Several help texts
# already said "combine with nothing else" — prose only. This guard
# enforces it inside run()'s established PRE-WORK ValueError window
# (after parse and the R-14 scalar guards, before the config read,
# before any lock, before any DB file): a bounded single-line ValueError
# naming the conflicting flags, exit 1, nothing executed. The action
# branches themselves are untouched — the multi-action combinations
# simply stop being reachable.
# ---------------------------------------------------------------------------

# The ACTION lever set. --duplicate-report counts as an action ONLY in
# its bare audit shape (args.duplicate_report is True); with a PATH it
# is the DEFER-UNVERIFIED-1 input modifier for --defer-source, not an
# action (the existing pre-work PATH guards stay in charge of it).
_ACTION_LEVERS = (
    "--revise", "--recover", "--clear-schema-cache", "--list-deadletters",
    "--open-request", "--clear-request", "--list-requests", "--unlock",
    "--export-check", "--decide-license", "--decide-split-role",
    "--retire-source", "--defer-source", "--duplicate-report",
    "--release-build", "--release-gate",
)

# The modifier consumption map, read off the helper bodies (LEVER-GUARD-1
# report enumerates the sites): which action levers actually consume each
# scoping/input modifier. An action not listed here never reads the
# modifier, so combining them used to be the silent-ignore defect class.
_LEVER_MODIFIER_CONSUMERS = {
    # target_cats (from --category) is consumed by: revise (loop),
    # recover (_recovery_delete_dataset_rows), clear-schema-cache
    # (_recovery_clear_schema_cache), list-deadletters (consulted at the
    # recover-hint suffix), export-check (_run_export_check ->
    # build_export_gate_report), decide-license (state-row loops),
    # retire-source / defer-source (view sweeps), duplicate-report bare
    # (requested_category). NOT consumed: open/clear/list-request
    # (ids only), unlock (returns before any scoping), decide-split-role
    # (its target_cats argument is never read).
    "--category": {
        "--revise", "--recover", "--clear-schema-cache",
        "--list-deadletters", "--export-check", "--decide-license",
        "--retire-source", "--defer-source", "--duplicate-report",
    },
    # args.dataset: _recovery_clear_schema_cache only (log line + scope).
    "--dataset": {"--clear-schema-cache"},
    # _run_retire_source reads both (required there); nothing else does.
    "--retire-note": {"--retire-source"},
    "--retired-by": {"--retire-source"},
    # _run_defer_source reads both (required there); nothing else does.
    "--defer-note": {"--defer-source"},
    "--deferred-by": {"--defer-source"},
    # _run_decide_license and _run_decide_split_role both read
    # decision/decision_note/decided_by; --decision-sha is read by
    # _run_decide_license ONLY; --decision-split by
    # _run_decide_split_role ONLY (required there).
    "--decision": {"--decide-license", "--decide-split-role"},
    "--decision-sha": {"--decide-license"},
    "--decision-note": {"--decide-license", "--decide-split-role"},
    "--decided-by": {"--decide-license", "--decide-split-role"},
    "--decision-split": {"--decide-split-role"},
    # args.duplicate_threshold reaches _run_duplicate_report (bare
    # audit) only; --defer-source stores the PATH report block verbatim.
    "--duplicate-threshold": {"--duplicate-report"},
}

# Harvest mode (no action lever) consumes exactly one scoping modifier:
# --category (the per-category loop); every other modifier above is
# dead there too. The harvest knobs are handled separately (L2).
_LEVER_HARVEST_MODIFIERS = {"--category"}


class _SuppliedFlagAction(argparse.Action):
    """Records EXPLICITLY supplied flags whose argparse default is
    indistinguishable from a passed value (--workers 1 == the shipped
    default; LEVER-GUARD-1 must still refuse it with an action lever).
    The set lives on the parse namespace, which is fresh per parse_args
    call, so repeated run() invocations in one process never accumulate;
    resolved values and the --help surface are unchanged."""

    def __call__(self, parser, namespace, values, option_string=None):
        supplied = getattr(namespace, "_supplied_flags", None)
        if supplied is None:
            supplied = set()
            setattr(namespace, "_supplied_flags", supplied)
        supplied.add(self.dest)
        setattr(namespace, self.dest, values)


def _active_action_levers(args: argparse.Namespace) -> List[str]:
    """The action levers present in this invocation, in _ACTION_LEVERS
    order (bare --duplicate-report only — a PATH is an input, not an
    action)."""
    present = {
        "--revise": bool(args.revise),
        "--recover": args.recover is not None,
        "--clear-schema-cache": bool(args.clear_schema_cache),
        "--list-deadletters": bool(args.list_deadletters),
        "--open-request": args.open_request is not None,
        "--clear-request": args.clear_request is not None,
        "--list-requests": bool(args.list_requests),
        "--unlock": bool(args.unlock),
        "--export-check": bool(args.export_check),
        "--decide-license": args.decide_license is not None,
        "--decide-split-role": args.decide_split_role is not None,
        "--retire-source": args.retire_source is not None,
        "--defer-source": args.defer_source is not None,
        "--duplicate-report": args.duplicate_report is True,
        "--release-build": args.release_build is not None,
        "--release-gate": args.release_gate is not None,
    }
    return [name for name in _ACTION_LEVERS if present[name]]


def _lever_guard(args: argparse.Namespace) -> None:
    """LEVER-GUARD-1: the pre-work refusal validation (L1-L3). Raises a
    bounded single-line ValueError naming the conflicting flags; returns
    None when the invocation is legal. Touches nothing — no config read,
    no lock, no file, no DB (every message is composed from fixed flag
    names only, so it is single-line and bounded by construction)."""
    supplied = getattr(args, "_supplied_flags", None) or set()
    actions = _active_action_levers(args)

    # L1: one action lever per invocation.
    if len(actions) > 1:
        if set(actions) == {"--defer-source", "--duplicate-report"}:
            # L6 carve-out: this pair already had a dedicated loud
            # refusal (DEFER-UNVERIFIED-1, formerly inside
            # _run_defer_source); its exact wording is preserved and the
            # refusal simply moves EARLIER (still nothing executed).
            raise ValueError(
                "--defer-source takes a PATH with --duplicate-report (the"
                " bare flag form runs the standalone audit — it is not an"
                " input)"
            )
        raise ValueError(
            f"one action lever per invocation: {' + '.join(actions)} are"
            " mutually exclusive actions — run() would silently drop or"
            " silently co-fire them (LEVER-GUARD-1); drop all but one"
        )
    action = actions[0] if actions else None

    # L2: the harvest-mode knobs refuse with ANY action lever (harvest
    # mode — no action — keeps them working).
    if action is not None:
        knobs = {
            "--workers": "workers" in supplied,
            "--timeout": "timeout" in supplied,
            "--no-schema-cache": bool(args.no_schema_cache),
            "--kaggle-config": args.kaggle_config is not None,
            "--discovery-config": args.discovery_config is not None,
        }
        for knob, present in knobs.items():
            if present:
                raise ValueError(
                    f"{knob} is a harvest-mode flag; it cannot be"
                    f" combined with the action lever {action}"
                    " (LEVER-GUARD-1)"
                )

    # L3: dead modifiers refuse — a scoping/input modifier must be
    # consumed by the single action lever (or, with no action, by the
    # harvest path itself).
    modifiers = {
        "--category": args.category is not None,
        "--dataset": args.dataset is not None,
        "--retire-note": args.retire_note is not None,
        "--retired-by": args.retired_by is not None,
        "--defer-note": args.defer_note is not None,
        "--deferred-by": args.deferred_by is not None,
        "--decision": args.decision is not None,
        "--decision-sha": args.decision_sha is not None,
        "--decision-note": args.decision_note is not None,
        "--decided-by": args.decided_by is not None,
        "--decision-split": args.decision_split is not None,
        "--duplicate-threshold": "duplicate_threshold" in supplied,
    }
    for modifier, present in modifiers.items():
        if not present:
            continue
        owners = " + ".join(sorted(_LEVER_MODIFIER_CONSUMERS[modifier]))
        if action is None:
            if modifier in _LEVER_HARVEST_MODIFIERS:
                continue
            raise ValueError(
                f"{modifier} is consumed only by the action lever(s)"
                f" {owners}; with harvest mode it is silently ignored"
                " (LEVER-GUARD-1 refuses dead modifiers)"
            )
        if action not in _LEVER_MODIFIER_CONSUMERS[modifier]:
            raise ValueError(
                f"{modifier} is not consumed by {action} (it belongs to"
                f" {owners}) — LEVER-GUARD-1 refuses dead modifiers"
                " instead of silently dropping them"
            )


def _record_request_tombstone(state_db: HarvesterStateDB, request_id: str) -> None:
    """--open-request: record the open-request tombstone (idempotent -
    a re-open preserves the original opened_at)."""
    existing = state_db.conn.execute(
        "SELECT opened_at FROM request_tombstones WHERE request_id=?",
        (request_id,),
    ).fetchone()
    if existing is not None:
        LOG.info(
            f"OPEN-REQUEST {request_id}: already open (opened_at="
            f"{existing[0]}) - tombstone unchanged (opening is idempotent)."
        )
        return
    opened_at = datetime.now(timezone.utc).isoformat()
    state_db.conn.execute(
        "INSERT INTO request_tombstones (request_id, opened_at) VALUES (?, ?)",
        (request_id, opened_at),
    )
    state_db.conn.commit()
    LOG.info(
        f"OPEN-REQUEST {request_id}: recorded open-request tombstone"
        f" (opened_at={opened_at}). All other request state lives in the"
        " Corpus Architect (CA CONTRACT §9a) - the harvester keeps this"
        " id and nothing else."
    )


def _delete_request_tombstone(state_db: HarvesterStateDB, request_id: str) -> None:
    """--clear-request: delete the tombstone once the Corpus Architect
    has cleared the work (idempotent - an absent id is a 0-row no-op)."""
    cur = state_db.conn.execute(
        "DELETE FROM request_tombstones WHERE request_id=?", (request_id,)
    )
    state_db.conn.commit()
    if cur.rowcount:
        LOG.info(
            f"CLEAR-REQUEST {request_id}: tombstone removed - the harvester"
            " no longer holds this request open (all remaining state lives"
            " in the Corpus Architect)."
        )
    else:
        LOG.info(
            f"CLEAR-REQUEST {request_id}: no open tombstone found (nothing"
            " to do - clearing is idempotent)."
        )


def _log_request_tombstones(state_db: HarvesterStateDB) -> None:
    """--list-requests: read-only inventory of the open request ids
    (sorted, with opened_at) or the clear empty message."""
    rows = state_db.conn.execute(
        "SELECT request_id, opened_at FROM request_tombstones ORDER BY request_id"
    ).fetchall()
    if not rows:
        LOG.info("No open request tombstones - the harvester holds no open requests.")
        return
    LOG.info(f"OPEN REQUESTS ({len(rows)}):")
    for request_id, opened_at in rows:
        LOG.info(f"REQUEST {request_id} opened_at={opened_at}")


# ---------------------------------------------------------------------------
# P0-3 (remediation report 2026-12-02, "Enforce license policy at
# promotion"): the STRICT EXPORT GATE. Harvest-time license handling stays
# permissive (discovery keeps working; missing metadata is allowed with a
# visible warning) — but PROMOTION to a training/benchmark release must
# resolve a policy decision for EVERY contributor and revision, against
# the records actually exported (the materialized train/eval views), not
# the state-DB intentions.
#
# Per-contributor verdicts, in resolution order:
#   decision row (license_decisions) — "allow" -> ALLOWED, "block" ->
#     REVOKED (the operator's recorded review outcome wins over policy);
#   state row missing for the contributor        -> STATE_MISSING;
#   contributor's staging revision != the state
#     row's revision (the rows predate the state) -> REVISION_STALE;
#   no provenance sidecar (pre-P0 staging)       -> LEGACY_PROVENANCE;
#   sidecar split role is "holdout"              -> HOLDOUT_SPLIT;
#   license missing                              -> REVIEW_MISSING;
#   license "other" (the custom-license
#     catch-all)                                 -> REVIEW_CUSTOM;
#   multi-license value ("a | b")                -> REVIEW_AMBIGUOUS;
#   license not matched by the allowlist         -> BLOCKED_ALLOWLIST;
#   otherwise (single, allowlisted license)      -> ALLOWED (policy-resolved).
#
# Every non-ALLOWED verdict BLOCKS the export. The report is written to
# <output_dir>/export_gate_report.json (atomic), and the run exits
# RUN_EXIT_EXPORT_BLOCKED when anything blocked. Sidecars are produced by
# every post-P0 harvest, so a corpus re-harvested once under this code
# resolves LEGACY_PROVENANCE naturally.
# ---------------------------------------------------------------------------
EXPORT_GATE_SCHEMA_VERSION = 1


def _license_review_kind(license_value: Optional[str]) -> Optional[str]:
    """
    The strict-gate review classification of a license VALUE (before any
    allowlist check): None = resolves cleanly (single concrete value);
    "missing" / "custom" / "ambiguous" = must go to review.
    """
    if license_value is None or not str(license_value).strip():
        return "missing"
    parts = [p for p in (seg.strip() for seg in str(license_value).split("|")) if p]
    if not parts:
        return "missing"
    if len(parts) > 1:
        return "ambiguous"
    if parts[0].lower() == "other":
        return "custom"
    return None


def _resolve_license_verdict(
    state_db: HarvesterStateDB,
    ds_id: str,
    cat: str,
    sha_key: str,
    state_row: Dict[str, Any],
    license_allowlist: List[str],
) -> Tuple[str, str]:
    """The shared license-resolution tail of the export-gate verdict chain
    (explicit per-revision decision wins; missing/custom/ambiguous go to
    review; allowlist match resolves by policy)."""
    decision = state_db.get_license_decision(ds_id, cat, sha_key)
    if decision is not None:
        if decision["decision"] == "allow":
            return "ALLOWED", "DECISION_ALLOW"
        return "BLOCKED", "DECISION_BLOCK"
    license_value = state_row.get("license")
    review_kind = _license_review_kind(license_value)
    if review_kind == "missing":
        return "REVIEW", "LICENSE_MISSING"
    if review_kind == "custom":
        return "REVIEW", "LICENSE_CUSTOM"
    if review_kind == "ambiguous":
        return "REVIEW", "LICENSE_AMBIGUOUS"
    if not _license_allowed(str(license_value), license_allowlist):
        return "BLOCKED", "LICENSE_NOT_ALLOWED"
    return "ALLOWED", "POLICY_RESOLVED"


class _NonstandardJSONNumber(ValueError):
    """A NaN / Infinity / -Infinity literal — valid for Python's json
    decoder extensions but NOT for RFC 8259 §6, the interchange grammar
    the materialized views must conform to (audit iter2 F1)."""


def _reject_nonstandard_json_number(literal: str) -> Any:
    """`json.loads` parse_constant hook: the three Python-extension
    float literals are rejected outright instead of parsing to
    float('nan')/float('inf')."""
    raise _NonstandardJSONNumber(f"nonstandard numeric literal {literal!r}")


def _scan_gate_view(path: Path) -> Tuple[List[Tuple[int, Dict[str, Any]]], List[Dict[str, Any]]]:
    """
    Audit P0P1-2026-12-02_iter1 (F1): the STRICT view scan the export gate
    uses instead of the tolerant `_read_jsonl` (whose silent skips are
    exactly what let an incomplete export pass). Returns
    (usable_records, failures) where each usable record is
    (1-based line number, record) — the line feeds the export-surface
    membership check (iter3 audit F2a) — and each failure is
    {"view": set by caller, "line": int|None, "reason": str}.

    Blocking conditions: a missing file (VIEW_MISSING — both requested
    views of a category must exist; an intentionally EMPTY but readable
    file is valid), an unreadable file (VIEW_UNREADABLE), invalid UTF-8
    (VIEW_UNDECODABLE), a malformed nonblank JSONL line (MALFORMED_JSONL),
    a nonstandard numeric literal anywhere in a record — NaN, Infinity,
    -Infinity (NONSTANDARD_NUMBER; audit iter2 F1), a record the parser
    cannot consume within its configured limits — the int/str conversion
    limit on huge integer literals, the recursion limit on deep nesting
    (PARSER_LIMIT; audit iter2 F1), a parsed non-object record
    (NON_OBJECT_RECORD), and a record without usable source/revision
    fields (UNUSABLE_SOURCE_FIELD / UNUSABLE_REVISION_FIELD — blank or
    the "unknown" sentinel). Line numbers are 1-based over the
    newline-exact split (the `_read_jsonl` model), counted over the raw
    file including blank lines.
    """
    if not path.exists():
        return [], [{"line": None, "reason": "VIEW_MISSING"}]
    try:
        text = path.read_text(encoding="utf-8")
    except UnicodeDecodeError:
        return [], [{"line": None, "reason": "VIEW_UNDECODABLE"}]
    except OSError:
        return [], [{"line": None, "reason": "VIEW_UNREADABLE"}]
    records: List[Tuple[int, Dict[str, Any]]] = []
    failures: List[Dict[str, Any]] = []
    for line_no, line in enumerate(re.split(r"\r\n|\r|\n", text), start=1):
        line = line.strip()
        if not line:
            continue
        try:
            rec = json.loads(line, parse_constant=_reject_nonstandard_json_number)
        except _NonstandardJSONNumber:
            failures.append({"line": line_no, "reason": "NONSTANDARD_NUMBER"})
            continue
        except json.JSONDecodeError:
            failures.append({"line": line_no, "reason": "MALFORMED_JSONL"})
            continue
        except (ValueError, RecursionError):
            # Iter2 (F1): expected parser failures and resource limits —
            # the int<->str conversion limit (a huge integer literal)
            # raises a plain ValueError, deep nesting a RecursionError —
            # are categorized view failures with the affected line, never
            # escapes out of the report builder.
            failures.append({"line": line_no, "reason": "PARSER_LIMIT"})
            continue
        if not isinstance(rec, dict):
            failures.append({"line": line_no, "reason": "NON_OBJECT_RECORD"})
            continue
        source = rec.get("source_dataset")
        if not isinstance(source, str) or not source.strip():
            failures.append({"line": line_no, "reason": "UNUSABLE_SOURCE_FIELD"})
            continue
        sha_field = rec.get("sha")
        if (
            not isinstance(sha_field, str)
            or not sha_field.strip()
            or sha_field.strip() == _SHA_SENTINEL
        ):
            failures.append({"line": line_no, "reason": "UNUSABLE_REVISION_FIELD"})
            continue
        records.append((line_no, rec))
    return records, failures


def _validate_staging_provenance(
    provenance: Dict[str, Any],
    ds_id: str,
    sha_key: str,
    state_row: Optional[Dict[str, Any]],
    cat_dir: Path,
) -> Optional[str]:
    """
    Audit P0P1-2026-12-02_iter1 (F2): validate the provenance EVIDENCE for
    one contributor. Returns a BLOCK reason, or None when the evidence is
    valid and the revision is proven pinned for BOTH opens.

    - schema tag must be the supported `provenance.v2` -> PROVENANCE_INVALID
    - required identifying/transformation fields non-blank (dataset_id,
      revision, split, transform_version, source_row_locator)
      -> PROVENANCE_INVALID
    - sidecar dataset/revision must match the contribution checked
      -> PROVENANCE_MISMATCH
    - iter2 (F2) trusted stream identity: the state row must RECORD the
      stream shape (a non-blank `split` signal in its schema_json) —
      absent/torn stream identity blocks on its own
      -> STREAM_IDENTITY_MISSING; the sidecar's split must match it, and
      its config must match with the unambiguous default representation
      (absent == None == default; a recorded nondefault config must match
      exactly) -> PROVENANCE_MISMATCH
    - iter2 (F2) content binding: the sidecar's `records_staged` must
      equal the corpus staging file's actual record count, and when
      records were staged the `staging_sha256` binding must match the
      file's bytes — a partial staging/sidecar update (a retry that
      rewrote one without the other) is a mismatched pair
      -> STAGING_MISSING / STAGING_EVIDENCE_MISMATCH
    - truthful pin evidence: both opens must have actually passed the
      revision to the loader -> REVISION_UNPINNED
    """
    if provenance.get("schema") != PROVENANCE_SCHEMA_VERSION:
        return "PROVENANCE_INVALID"
    for field in ("dataset_id", "revision", "split", "transform_version", "source_row_locator"):
        value = provenance.get(field)
        if not isinstance(value, str) or not value.strip():
            return "PROVENANCE_INVALID"
    if provenance["dataset_id"] != ds_id or provenance["revision"] != sha_key:
        return "PROVENANCE_MISMATCH"
    # Iter2 (F2): the contribution needs TRUSTED stream identity — the
    # state row's recorded split/config (LIVE-5 signals). A state row
    # whose stream shape is absent or torn cannot corroborate the
    # sidecar, so the comparison can no longer be silently skipped.
    if state_row is not None:
        try:
            sj = json.loads(state_row.get("schema_json") or "{}")
        except (TypeError, ValueError):
            sj = None
        if not isinstance(sj, dict) or not str(sj.get("split") or "").strip():
            return "STREAM_IDENTITY_MISSING"
        if str(sj.get("split")) != str(provenance.get("split")):
            return "PROVENANCE_MISMATCH"
        # Config: the unambiguous default representation is None — the
        # state recording's sparse idiom OMITS the key when no config was
        # chosen, and the sidecar writes None. Absent == default on both
        # sides; a RECORDED nondefault config must match exactly.
        sj_cfg = sj.get("config")
        p_cfg = provenance.get("config")
        norm = lambda v: None if v is None else str(v)
        if norm(sj_cfg) != norm(p_cfg):
            return "PROVENANCE_MISMATCH"
    # Iter2 (F2): content binding — the evidence must describe the
    # staging BYTES that back this contribution.
    records_staged = provenance.get("records_staged")
    if (
        not isinstance(records_staged, int)
        or isinstance(records_staged, bool)
        or records_staged < 0
    ):
        return "PROVENANCE_INVALID"
    staging_path = _corpus_staging_path(cat_dir, ds_id, sha_key)
    staged_count = len(_read_jsonl(staging_path)) if staging_path.exists() else 0
    if staged_count != records_staged:
        return "STAGING_EVIDENCE_MISMATCH"
    if records_staged > 0:
        binding = provenance.get("staging_sha256")
        if not isinstance(binding, str) or not binding.strip():
            return "PROVENANCE_INVALID"
        if binding != _file_sha256(staging_path):
            return "STAGING_EVIDENCE_MISMATCH"
    if (
        provenance.get("revision_pinned_preview") is not True
        or provenance.get("revision_pinned_bulk") is not True
    ):
        return "REVISION_UNPINNED"
    return None


def build_export_gate_report(
    out_dir: Path,
    state_db: HarvesterStateDB,
    categories: List[str],
    license_allowlist: List[str],
) -> Tuple[Dict[str, Any], bool]:
    """
    The P0-3 strict export gate. Reads the MATERIALIZED train/eval views
    (what would actually be exported), groups them into per-contributor
    (source_dataset, revision) records, resolves each per the verdict
    order above, and returns (report_dict, all_resolved). Read-only:
    no staging, DB-write, or manifest side effects (the report JSON is
    written by the caller).

    Audit P0P1-2026-12-02_iter1 hardening (F1/F2/F3):
    - F1: the views are scanned STRICTLY (_scan_gate_view). A missing,
      unreadable, undecodable or malformed view — or a record without
      usable source/revision fields — is a blocking view failure
      independent of contributor verdicts (an intentionally empty but
      readable view is valid). Failures ride the report as
      categories.<cat>.view_failures with the view, line and reason.
    - F2: revision + provenance evidence is validated BEFORE license
      resolution: missing/blank/sentinel revisions cannot group;
      PROVENANCE_INVALID / PROVENANCE_MISMATCH / REVISION_UNPINNED all
      block (an unpinned compatibility-loader acquisition is retained
      in acquisition but blocked from export). Iter-2 hardening: the
      state row must record the stream shape itself (missing split
      signal -> STREAM_IDENTITY_MISSING), split and config are validated
      together against it (absent == default config; a nondefault config
      must match exactly), and the sidecar's content binding
      (records_staged / staging_sha256) is re-verified against the
      physical staging file — a partial staging/sidecar update cannot
      approve old bytes under new evidence. Iter-3 hardening (F2a): the
      exported rows THEMSELVES are checked against that staging — every
      materialized train/eval record's content must be a member of the
      sidecar-bound staging (deduplicated exports stay valid), so a
      stale publication cannot pass under a newer staging binding
      (EXPORT_ROW_UNSOURCED).
    - F3: holdout precedence is absolute (HOLDOUT_SPLIT blocks even an
      explicitly allowed license); an unknown-role split (e.g.
      `filedata`) needs a reviewed training-role decision scoped to
      (dataset, split) in the `split_role_decisions` ledger before the
      license verdict is consulted (SPLIT_ROLE_UNREVIEWED /
      SPLIT_ROLE_BLOCKED).
    - SRC-RETIRE-1 (operator ruling 2026-12-04): the report carries a
      top-level `retired_sources` section — every `retired_sources`
      ledger row whose category is in scope (dataset, category, revision
      at retirement, rows removed per view, retired_by, note,
      retired_at). A retirement deletes the dataset's view rows, so it
      no longer GROUPS as a contributor (verdicts are per (dataset,
      revision) found in the views); the section keeps the exclusion and
      its rationale visible to the promotion decision beside the
      verdicts. Read-only: the gate never mutates the ledger, and an
      empty ledger yields an empty section (the key is always present).
    - DEFER-UNVERIFIED-1 (operator ruling 2026-12-05): the report carries
      the same-shaped top-level `deferred_sources` section — every
      `deferred_sources` ledger row whose category is in scope, archive
      path + sha256 + bytes and the parsed duplicate profile included. A
      deferral MOVES the view rows into that archive, so the dataset no
      longer groups as a contributor and the gate can pass while the
      verification stays pending; the section is READ-ONLY EVIDENCE (a
      deferral is not a verdict and never gates), and the key is always
      present (empty list when nothing is deferred).
    """
    report: Dict[str, Any] = {
        "schema": EXPORT_GATE_SCHEMA_VERSION,
        "mode": "export-check",
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "harvester_version": HARVESTER_VERSION,
        "state_schema_version": SCHEMA_VERSION,
        "license_allowlist": list(license_allowlist),
        "categories": {},
        "contributors_total": 0,
        "contributors_blocked": 0,
        "rows_considered": 0,
        "view_failures_total": 0,
        # SRC-RETIRE-1: filled after the category pass (see the docstring).
        "retired_sources": [],
        # DEFER-UNVERIFIED-1: likewise filled after the category pass.
        "deferred_sources": [],
    }
    all_resolved = True
    for cat in categories:
        cat_dir = Path(out_dir) / cat
        contributors: Dict[Tuple[str, str], Dict[str, Any]] = {}
        view_stats: Dict[str, Dict[str, Any]] = {}
        view_failures: List[Dict[str, Any]] = []
        for view_name in ("train.jsonl", "eval.jsonl"):
            path = cat_dir / view_name
            # F1: the STRICT scan — a missing, unreadable, undecodable or
            # malformed view is a gate failure INDEPENDENT of contributor
            # verdicts; only usable records group into contributors.
            records, failures = _scan_gate_view(path)
            for failure in failures:
                view_failures.append({"view": view_name, **failure})
            for line_no, rec in records:
                ds = str(rec.get("source_dataset"))
                sha_key = str(rec.get("sha")).strip()
                entry = contributors.setdefault(
                    (ds, sha_key), {"rows": 0, "views": [], "rev": _SHA_SENTINEL,
                                    "records": []}
                )
                entry["rows"] += 1
                # iter4 audit (F2a): remember each exported row's content
                # AND surface identity + location — the export SURFACE is
                # checked against the sidecar-bound staging below, with
                # every exported field in the membership key.
                entry["records"].append(
                    (view_name, line_no, _record_content_sha(rec), _record_surface_sha(rec))
                )
                if view_name not in entry["views"]:
                    entry["views"].append(view_name)
            view_stats[view_name] = {
                "exists": path.exists(),
                "rows": len(records),
                "sha256": _file_sha256(path) if path.exists() else None,
            }
        cat_report: Dict[str, Any] = {
            "views": view_stats,
            "view_failures": view_failures,
            "contributors": [],
            "blocked": 0,
        }
        for (ds_id, sha_key), info in sorted(contributors.items()):
            report["contributors_total"] += 1
            report["rows_considered"] += info["rows"]
            entry: Dict[str, Any] = {
                "dataset_id": ds_id,
                "revision": sha_key,
                "category": cat,
                "rows": info["rows"],
                "views": sorted(info["views"]),
            }
            state_row = state_db.dataset_row(ds_id, cat)
            # The sidecars live under <out_dir>/<category>/staging/ — the
            # same category-scoped root the views were read from.
            provenance = _read_staging_provenance(cat_dir, ds_id, sha_key)
            # F2: the evidence checks below run BEFORE license resolution —
            # an unresolved revision or invalid provenance blocks regardless
            # of any recorded license decision.
            if state_row is None:
                verdict, reason = "BLOCKED", "STATE_MISSING"
            elif _dataset_sha_key(state_row.get("sha")) != sha_key:
                verdict, reason = "BLOCKED", "REVISION_STALE"
            elif provenance is None:
                verdict, reason = "BLOCKED", "LEGACY_PROVENANCE"
            else:
                evidence_reason = _validate_staging_provenance(
                    provenance, ds_id, sha_key, state_row, cat_dir
                )
                if evidence_reason is not None:
                    verdict, reason = "BLOCKED", evidence_reason
                elif (unsourced := _export_surface_mismatch(
                    info["records"], cat_dir, ds_id, sha_key
                )):
                    # iter4 (F2a): the evidence may be impeccable — staging,
                    # sidecar and state all agree — while the MATERIALIZED
                    # rows still carry bytes from an earlier contribution
                    # (an interrupted final compaction leaves the old view
                    # in place), or a row that matches the staged
                    # replacement only in full_code (same answer, different
                    # question; changed unit_tests). The export surface is
                    # what ships, so every exported row's COMPLETE record
                    # must be a member of the sidecar-bound staging; a
                    # mismatch blocks even when every piece of evidence
                    # agrees with every other piece.
                    verdict, reason = "BLOCKED", "EXPORT_ROW_UNSOURCED"
                    entry["unsourced_rows"] = unsourced
                elif _source_split_role(provenance.get("split")) == "holdout":
                    # F3: evaluation protection has ABSOLUTE precedence —
                    # a holdout-split contributor is blocked even after
                    # license approval, and a name configured into both
                    # role lists resolves to holdout (so it can never
                    # reach this chain as train).
                    verdict, reason = "BLOCKED", "HOLDOUT_SPLIT"
                elif _source_split_role(provenance.get("split")) == "other":
                    # F3: an unknown-role source split (e.g. `filedata`)
                    # needs a reviewed training-role decision scoped to
                    # (dataset, split) — SEPARATE from the license
                    # decision. Unreviewed blocks even when the license is
                    # allowlisted or explicitly allowed.
                    split_name = str(provenance.get("split")).strip()
                    role_decision = state_db.get_split_role_decision(ds_id, split_name)
                    if role_decision is None:
                        verdict, reason = "REVIEW", "SPLIT_ROLE_UNREVIEWED"
                    elif role_decision["decision"] == "allow":
                        # approved within its (dataset, split) scope — the
                        # license verdict still applies on top.
                        verdict, reason = _resolve_license_verdict(
                            state_db, ds_id, cat, sha_key, state_row, license_allowlist
                        )
                    else:
                        verdict, reason = "BLOCKED", "SPLIT_ROLE_BLOCKED"
                else:
                    verdict, reason = _resolve_license_verdict(
                        state_db, ds_id, cat, sha_key, state_row, license_allowlist
                    )
            entry["verdict"] = verdict
            entry["reason"] = reason
            if state_row is not None:
                entry["state_license"] = state_row.get("license")
                entry["state_status"] = state_row.get("status")
            if verdict != "ALLOWED":
                cat_report["blocked"] += 1
                report["contributors_blocked"] += 1
                all_resolved = False
            cat_report["contributors"].append(entry)
        # F1: view failures block INDEPENDENTLY of contributor verdicts —
        # an incomplete, unreadable or malformed export is not exportable
        # even when every parsed contributor resolves cleanly.
        if view_failures:
            all_resolved = False
            report["view_failures_total"] = report.get("view_failures_total", 0) + len(view_failures)
        report["categories"][cat] = cat_report
    # SRC-RETIRE-1: surface the recorded exclusions for the scoped
    # categories (state + staging + sidecars may all still exist behind a
    # retirement — what makes a dataset a NON-contributor is its absent
    # view rows; the ledger section is where the promotion decision reads
    # the exclusion and its rationale).
    report["retired_sources"] = state_db.list_retired_sources(categories)
    # DEFER-UNVERIFIED-1: the pending-verification deferrals for the scoped
    # categories ride the same read-only shape (archive evidence, not a
    # verdict — the gate logic above is untouched by them).
    report["deferred_sources"] = state_db.list_deferred_sources(categories)
    return report, all_resolved


def _file_sha256(path: Path) -> Optional[str]:
    """Streamed sha256 of a file's bytes; None when unreadable."""
    digest = hashlib.sha256()
    try:
        with open(path, "rb") as fh:
            for chunk in iter(lambda: fh.read(1 << 20), b""):
                digest.update(chunk)
    except OSError:
        return None
    return digest.hexdigest()


def _run_decide_license(args: argparse.Namespace, global_cfg: Dict[str, Any], target_cats: List[str]) -> int:
    """
    --decide-license: record the operator's review decision for one
    contributor (the P0-3 ledger). Offline, lock-guarded, idempotent.
    """
    if args.decision is None:
        raise ValueError("--decide-license requires --decision allow|block")
    decision = args.decision.strip().lower()
    lock_path = _run_lock_path(global_cfg)
    if not _acquire_run_lock(lock_path, "decide-license"):
        return RUN_EXIT_LOCKED
    state_db = HarvesterStateDB(global_cfg["state_db"])
    try:
        if args.decision_sha:
            sha_key = str(args.decision_sha)
        else:
            resolved: Optional[str] = None
            for cat in target_cats:
                row = state_db.dataset_row(args.decide_license, cat)
                if row is not None:
                    resolved = _dataset_sha_key(row.get("sha"))
                    break
            if resolved is None:
                LOG.error(
                    f"DECIDE {args.decide_license}: no state row in the scoped"
                    " categories; pass --decision-sha explicitly."
                )
                return 1
            sha_key = resolved
        written_any = False
        for cat in target_cats:
            if args.decision_sha or state_db.dataset_row(args.decide_license, cat) is not None:
                state_db.set_license_decision(
                    args.decide_license,
                    cat,
                    sha_key,
                    decision,
                    decided_by=args.decided_by,
                    note=args.decision_note,
                )
                LOG.info(
                    f"DECISION {decision.upper()} recorded for {args.decide_license}"
                    f" [{cat}] revision {sha_key}"
                    + (f" ({args.decision_note})" if args.decision_note else "")
                )
                written_any = True
        if not written_any:
            LOG.error(
                f"DECIDE {args.decide_license}: no state rows in the scoped"
                f" categories ({', '.join(target_cats)}); nothing recorded."
            )
            return 1
    finally:
        state_db.close()
        _release_run_lock(lock_path)
    return 0


def _run_decide_split_role(
    args: argparse.Namespace, global_cfg: Dict[str, Any], target_cats: List[str]
) -> int:
    """
    --decide-split-role (audit P0P1-2026-12-02_iter1, F3): record the
    operator's training-eligibility decision for one source split
    (dataset, split) in the `split_role_decisions` ledger. Offline,
    lock-guarded, idempotent. Deliberately separate from
    --decide-license: a source split's role and a contributor's license
    are distinct reviews. Holdout-named splits are refused outright.
    """
    if args.decision is None:
        raise ValueError("--decide-split-role requires --decision allow|block")
    if not args.decision_split or not str(args.decision_split).strip():
        raise ValueError("--decide-split-role requires --decision-split NAME")
    decision = args.decision.strip().lower()
    split_name = str(args.decision_split).strip()
    if _source_split_role(split_name) == "holdout":
        LOG.error(
            f"DECIDE-SPLIT-ROLE {args.decide_split_role}: split {split_name!r} is a"
            " held-out split; its role is not decidable (evaluation protection"
            " is absolute)."
        )
        return 1
    lock_path = _run_lock_path(global_cfg)
    if not _acquire_run_lock(lock_path, "decide-split-role"):
        return RUN_EXIT_LOCKED
    state_db = HarvesterStateDB(global_cfg["state_db"])
    try:
        state_db.set_split_role_decision(
            args.decide_split_role,
            split_name,
            decision,
            decided_by=args.decided_by,
            note=args.decision_note,
        )
        LOG.info(
            f"SPLIT-ROLE DECISION {decision.upper()} recorded for"
            f" {args.decide_split_role} split {split_name!r}"
            + (f" ({args.decision_note})" if args.decision_note else "")
        )
    finally:
        state_db.close()
        _release_run_lock(lock_path)
    return 0


# ---------------------------------------------------------------------------
# SRC-RETIRE-1 (operator ruling 2026-12-04, promotion review): the
# --retire-source exclusion lever. Escalation 2 of the production
# requalification report ruled 9 contributors (8 upstream train-split
# removals, 1 model rejection — 532 legacy rows) EXCLUDED from the
# release inventory; no CLI command removed a source's rows from the
# exported views, so the export gate kept reporting them as blocked.
# This lever executes an exclusion:
#
#   SCOPE. One (dataset, category) per invocation, scoped by --category
#   (default: every configured category — one ledger row per category
#   the dataset actually contributes to or is known in).
#
#   VIEWS. The train/eval view files are the export surface; the gate
#   groups contributors FROM the views, so removing the dataset's rows
#   makes it a non-contributor (state row, staging and sidecars may all
#   remain — the views are the authority for membership). The rewrite is
#   a LINE-LEVEL filter over the raw bytes: a row is removed exactly
#   when its JSON parses to an object whose str(source_dataset) equals
#   the dataset id (the gate's own grouping key); EVERY surviving seg-
#   ment — other datasets' rows, blank lines, torn/non-JSON lines, even
#   an undecodable byte run — is written back VERBATIM, terminators
#   included (\r\n / \r / \n per the newline-exact reader model), so the
#   line-ending discipline of the file is preserved byte-for-byte. The
#   write is the established atomic discipline (sibling .tmp + flush +
#   fsync + os.replace, the _atomic_write_jsonl/_atomic_write_lines
#   family); the binary write is deliberate — _atomic_write_jsonl would
#   re-serialize records (losing key order and byte identity of any
#   foreign line) and _atomic_write_lines would normalize terminators —
#   both violate the verbatim requirement. A file with nothing to remove
#   is NOT rewritten at all (idempotency, and no crash-window churn); a
#   file whose every row retires becomes EMPTY, never deleted (an empty
#   readable view is valid to the gate — VIEW_MISSING would block).
#
#   LEDGER. Every executed retirement records one `retired_sources` row
#   (revision current at retirement, rows removed per view, identity,
#   rationale, UTC timestamp). A re-retirement that removes 0 rows and
#   finds its ledger row is a pure no-op: no rewrite, no ledger touch —
#   the original event's evidence survives the repeat invocation.
#
#   PRESERVES (the --recover discipline): staging files, provenance
#   sidecars, the quarantine view (quarantine.jsonl / staging/
#   quarantine), revised.jsonl and the state rows — retirement is an
#   EXPORT-EXCLUSION, not a deletion of acquired content. Documented
#   boundary (post-HARDEN-1/live13): compaction is now LEDGER-AWARE —
#   it filters ledgered (dataset, category) rows out of staging at
#   :4042-4043, so a later harvest/revise compaction can no longer
#   re-materialize a retired dataset's rows; the retire -> check ->
#   promote ordering is therefore no longer required for durability
#   (the gate report's retired_sources section remains the operator
#   cross-check before promotion). The only re-appearance paths are a
#   crash-window/manual restore, or removing the ledger row.
#
#   EXECUTION. Offline (no Hub, no LLM), under the run lockfile with its
#   own mode name ("retire-source" — a held harvest lock refuses with
#   RUN_EXIT_LOCKED like every other mutating action), standalone: it
#   exits after the retirement and composes with nothing else, like
#   --recover. --retire-note and --retired-by are REQUIRED: an exclusion
#   without attributable rationale is not evidence.
# ---------------------------------------------------------------------------


def _plan_dataset_view_strip(
    path: Path, dataset_id: str
) -> Tuple[int, List[str], List[Tuple[int, bytes]], Optional[bytes]]:
    """
    HARDEN-2 READ-ONLY planner behind the shared view filter: performs
    every byte of _strip_dataset_view_rows' work EXCEPT the write — it
    splits the file into (content, terminator) segments and removes every
    line whose JSON object's str(source_dataset) equals dataset_id, and
    returns (rows_removed, sha fields of the removed rows in file order,
    removed (1-based line number, raw segment bytes) pairs in file
    order, survivor bytes) where the survivor bytes are the exact
    concatenation of every surviving segment (content AND its own
    terminator, byte-for-byte verbatim) that _strip_dataset_view_rows
    would write. The deferral lever plans with THIS, derives its archive
    blob and provenance line map from the SAME plan, and only then
    rewrites the views — so the preserved evidence is durable before a
    single view byte changes. Missing file or nothing to remove ->
    (0, [], [], None) — the None survivors are the "no rewrite warranted"
    signal; a rewrite of a no-match file never happens.
    """
    if not path.exists():
        return 0, [], [], None
    data = path.read_bytes()
    # Split into (content, terminator) segments — the exact inverse of
    # the writer's line model, terminators attached, so a rewrite can
    # reproduce every surviving segment byte-for-byte.
    segments: List[Tuple[bytes, bytes]] = []
    i, n = 0, len(data)
    while i < n:
        j = i
        while j < n and data[j] not in (0x0A, 0x0D):
            j += 1
        if j < n:
            if data[j] == 0x0D and j + 1 < n and data[j + 1] == 0x0A:
                term = data[j : j + 2]
            else:
                term = data[j : j + 1]
            segments.append((data[i:j], term))
            i = j + len(term)
        else:
            segments.append((data[i:j], b""))
            i = n
    kept: List[bytes] = []
    removed = 0
    shas: List[str] = []
    removed_segments: List[Tuple[int, bytes]] = []
    for line_no, (content, term) in enumerate(segments, start=1):
        stripped = content.strip()
        matched = False
        sha_field: Optional[str] = None
        if stripped:
            try:
                rec = json.loads(stripped.decode("utf-8"))
            except (UnicodeDecodeError, ValueError, RecursionError):
                rec = None
            if isinstance(rec, dict) and str(rec.get("source_dataset")) == dataset_id:
                matched = True
                if isinstance(rec.get("sha"), str) and rec["sha"].strip():
                    sha_field = rec["sha"].strip()
        if matched:
            removed += 1
            removed_segments.append((line_no, content + term))
            if sha_field is not None:
                shas.append(sha_field)
        else:
            kept.append(content + term)
    if not removed:
        return 0, [], [], None
    survivors = b"".join(kept)
    return removed, shas, removed_segments, survivors


def _strip_dataset_view_rows(
    path: Path, dataset_id: str
) -> Tuple[int, List[str], List[Tuple[int, bytes]]]:
    """
    DEFER-UNVERIFIED-1 shared core of the audited SRC-RETIRE-1 view
    filter (see that block above — the read model, the match rule and the
    atomic rewrite are unchanged, so _retire_strip_view_rows keeps its
    exact byte-for-byte behaviour): HARDEN-2 splits this into the
    read-only _plan_dataset_view_strip plus the identical atomic write —
    plan the survivor bytes, then atomically rewrite the file with every
    surviving segment verbatim via _atomic_write_blob (the same sibling
    .tmp + flush + fsync + os.replace discipline, zero translation, the
    same bytes), returning (rows_removed, sha fields of the removed rows
    in file order, removed (1-based line number, raw segment bytes)
    pairs in file order). The extra third element is what lets the
    deferral lever archive the removed lines as raw bytes. Missing file
    or nothing to remove -> (0, [], []) WITHOUT a rewrite.
    """
    removed, shas, removed_segments, survivors = _plan_dataset_view_strip(
        path, dataset_id
    )
    if survivors is None:
        return 0, [], []
    _atomic_write_blob(path, survivors)
    return removed, shas, removed_segments


def _retire_strip_view_rows(path: Path, dataset_id: str) -> Tuple[int, List[str]]:
    """
    One view file's line-level retirement filter (see the SRC-RETIRE-1
    block above): removes every line whose JSON object's
    str(source_dataset) equals dataset_id (the export gate's own
    contributor key), atomically rewrites the file with every surviving
    segment byte-for-byte verbatim (content AND its own terminator —
    the newline-exact \r\n / \r / \n model of the record readers), and
    returns (rows_removed, sha fields of the removed rows in file order).
    Missing file or nothing to remove -> (0, []) WITHOUT a rewrite.
    Lines that do not decode/parse, or parse to a non-object, can never
    be attributed to the dataset and are preserved verbatim.
    DEFER-UNVERIFIED-1: the implementation is the shared
    _strip_dataset_view_rows core (same code, plus the removed-segment
    list the archive needs); the retirement's observable behaviour is
    unchanged.
    """
    removed, shas, _segments = _strip_dataset_view_rows(path, dataset_id)
    return removed, shas


def _run_retire_source(
    args: argparse.Namespace, global_cfg: Dict[str, Any], target_cats: List[str]
) -> int:
    """
    --retire-source: remove (dataset, category) from the exported
    train/eval views and record the exclusion in the retired_sources
    ledger (see the SRC-RETIRE-1 block above). Offline, lock-guarded,
    idempotent, standalone; exits 0 after the action (RUN_EXIT_LOCKED
    when another run holds the lockfile — nothing is removed then).
    """
    ds_id = str(args.retire_source)
    note = str(args.retire_note or "").strip()
    retired_by = str(args.retired_by or "").strip()
    if not note:
        raise ValueError('--retire-source requires a non-blank --retire-note "<rationale>"')
    if not retired_by:
        raise ValueError('--retire-source requires a non-blank --retired-by "<identity>"')
    lock_path = _run_lock_path(global_cfg)
    if not _acquire_run_lock(lock_path, "retire-source"):
        return RUN_EXIT_LOCKED
    state_db = HarvesterStateDB(global_cfg["state_db"])
    try:
        out_root = Path(global_cfg["output_dir"])
        total_removed = 0
        recorded = 0
        for cat in target_cats:
            cat_dir = out_root / cat
            train_removed, train_shas = _retire_strip_view_rows(cat_dir / "train.jsonl", ds_id)
            eval_removed, eval_shas = _retire_strip_view_rows(cat_dir / "eval.jsonl", ds_id)
            removed = train_removed + eval_removed
            existing = state_db.get_retired_source(ds_id, cat)
            if removed == 0 and existing is not None:
                # The idempotent no-op: views already exclude the dataset
                # and the ledger holds the event. Touch nothing — the
                # original evidence stands unchanged.
                LOG.info(
                    f"RETIRE {ds_id} [{cat}]: already retired"
                    f" ({existing['retired_at']}, by {existing['retired_by']}) —"
                    " 0 row(s) removed, ledger unchanged (idempotent no-op)."
                )
                continue
            state_row = state_db.dataset_row(ds_id, cat)
            if removed == 0 and existing is None and state_row is None:
                # The dataset contributes nothing to this category and
                # the category knows it neither (no state row, no prior
                # retirement) — recording a phantom exclusion row would
                # pollute the ledger; sweep-scope calls simply skip.
                continue
            row_shas = train_shas + eval_shas
            if state_row is not None:
                sha_key = _dataset_sha_key(state_row.get("sha"))
            else:
                sha_key = _dataset_sha_key(row_shas[0] if row_shas else None)
            state_db.set_retired_source(
                ds_id, cat, sha_key, train_removed, eval_removed, retired_by, note
            )
            recorded += 1
            total_removed += removed
            LOG.info(
                f"RETIRED {ds_id} [{cat}] revision {sha_key}: removed"
                f" {train_removed} train + {eval_removed} eval row(s) from the"
                " exported views — staging, sidecars and the quarantine view"
                f" untouched; recorded in retired_sources by {retired_by}."
            )
        if recorded == 0:
            LOG.info(
                f"RETIRE {ds_id}: nothing to retire in the scoped categories"
                f" ({len(target_cats)} checked — no view rows and no state row"
                " or a retirement already stands; the lever is idempotent)."
            )
        else:
            LOG.info(
                f"RETIRE {ds_id}: {total_removed} row(s) removed from the"
                f" exported views across {recorded} category(ies). The next"
                " --export-check no longer counts the dataset as a contributor"
                " and surfaces the retirement with its rationale."
            )
    finally:
        state_db.close()
        _release_run_lock(lock_path)
    return 0


# ---------------------------------------------------------------------------
# DEFER-UNVERIFIED-1 — THE RECOVERABLE DEFERRAL LEVER (--defer-source).
#
# Where --retire-source PERMANENTLY excludes a source, deferral MOVES its
# (dataset, category) rows out of the release views into a PRESERVED
# ARCHIVE and records a "pending-verification" ledger entry: the five
# blocked/unverified sources leave the train, the export gate can pass,
# and a later cross-source verification pass reads the archive +
# provenance + ledger instead of re-harvesting blind. No --restore lever
# is part of this task — the archive is the recovery material.
#
#   VIEWS. The byte filter is the shared _strip_dataset_view_rows core
#   of the audited SRC-RETIRE-1 helper: every surviving segment (other
#   datasets' rows, blank/torn/undecodable lines, an unterminated tail)
#   stays byte-for-byte verbatim including its own terminator; a file
#   with nothing to remove is NOT rewritten; a fully-deferred view is
#   emptied, NEVER deleted (an empty readable view is valid to the
#   gate). HARDEN-2 splits that core into the read-only planner
#   _plan_dataset_view_strip (removed rows + raw segments + survivor
#   bytes, zero writes) and the identical atomic write; _run_defer_source
#   consumes the PLANNER (archive and provenance derive from the same
#   plan that produces the survivor bytes), while _run_retire_source
#   keeps the strip-and-write helper with its own (count, shas)
#   projection, so the retirement behaviour is unchanged.
#
#   ARCHIVE. <output_dir>/<category>/deferred/<slug>@<sha>__<stamp>.jsonl
#   — the injective _staging_stem slug (no raw '/', '..' or separators;
#   the sha segment is slug-sanitized too) + a compact UTC stamp
#   (colon-free: Windows-hostile filenames are not an option) + a
#   uniquifier bump if the exact name is taken. Content is the removed
#   RAW SEGMENTS (train file first, then eval file, original order,
#   terminators attached) — a byte-identical replay of exactly what the
#   views lost. Written with the same binary atomic discipline as the
#   view rewrite (sibling .tmp + fsync + os.replace). A construction-
#   time guard asserts the path stays under deferred/.
#
#   PROVENANCE. A sibling <archive>.provenance.json (the _atomic_write_json
#   discipline) records: dataset, category, the revision display key and
#   the FULL set of view-row shas seen (the five targets have no state
#   row — the rows themselves are the revision evidence), per-view
#   deferral counts, the removed view/line locations IN ARCHIVE ORDER,
#   the archive path/sha256/bytes, the duplicate profile (the sources
#   block of a supplied DUP-CHECK-1 report, else null + a note — counts
#   are never invented), deferred_by, note, deferred_at (UTC, the SAME
#   stamp as the ledger row), status "pending-verification", an empty
#   verification_attempts list and deferral_history (the prior archive's
#   sha/path/counts when a re-materialization forced a re-deferral — the
#   chain survives N events by reading the prior sidecar).
#
#   LEDGER. One deferred_sources row per (dataset, category) — the
#   CURRENT archive after the latest deferral event (schema v10, PK
#   (dataset_id, category)). A 0-row re-deferral with a live entry is a
#   pure no-op: no rewrite, no archive, no ledger touch. Only a
#   crash-window/manual restore brings ledgered rows back again (since
#   HARDEN-1 compaction filters them at :4042-4043); such a re-deferral
#   still writes a NEW archive and UPSERTS the row; the prior archive
#   file stays on disk.
#
#   CRASH WINDOW (HARDEN-2 — archive-first ordering + recovery). The
#   steps run in THIS order: (1) each view is PLANNED read-only via
#   _plan_dataset_view_strip (survivors + removed raw segments + shas,
#   zero writes); (2) the archive blob and the provenance sidecar are
#   written FIRST — both derived from that same plan — so the preserved
#   evidence is durable before a single view byte changes; (3) the views
#   are atomically rewritten with the planned survivor bytes (a view the
#   dataset never matched is not rewritten); (4) the deferred_sources
#   ledger row lands LAST. A crash in window A (after archive/provenance,
#   before or during the view rewrite) leaves the rows still IN the views
#   with the archive already preserved and no ledger row: RE-RUNNING the
#   lever completes the strip and records the event. A duplicate archive
#   for the same rows is ACCEPTABLE and additive — both copies stand as
#   preserved evidence, no row is lost, and the ledger points at the
#   COMPLETING event's archive. A crash in window B (after the view
#   rewrite, before the ledger) leaves orphan provenance: archive +
#   sidecar on disk, no rows in the views, no ledger row. Re-running
#   detects exactly that shape — no planned rows, no ledger entry, a
#   matching well-formed sidecar under <category>/deferred/ — and
#   RE-RECORDS the ledger FROM the provenance (same archive path/sha/
#   bytes/counts/revision/identity/note/UTC/status, nothing invented,
#   no second archive required), so the event completes without
#   operator action. Recovery is idempotent and scoped to (dataset,
#   category); a malformed orphan is refused with a loud warning
#   instead of being completed from defective evidence. Bounded
#   residual: a window-B crash DURING a re-defer (the prior event's
#   ledger row still stands) keeps every row preserved in the new
#   archive + sidecar on disk, but the re-run's idempotent no-op leaves
#   the ledger pointing at the prior event — refreshing it needs the
#   operator (manual restore + re-defer, or a direct ledger upsert from
#   the sidecar). tests
#   test_defer_crash_window_write_order_and_staging_recovery pins the
#   order and drives both crash windows end to end.
#
#   DUPLICATE REPORT (input). --duplicate-report PATH beside --defer-
#   source reads an EXISTING DUP-CHECK-1 report, validates schema/mode
#   and that sources[dataset_id] exists, and stores that block as the
#   duplicate_profile evidence. Invalid JSON / wrong schema / wrong
#   mode / missing source / unreadable file: loud ValueError BEFORE the
#   lock — no view rewrite, no archive, no ledger write. The standalone
#   audit keeps its bare-flag form (nargs="?"); a path WITHOUT
#   --defer-source is refused the same way (one flag, two unambiguous
#   shapes — never a silent ignore of the operator's path).
#
#   EXECUTION. Offline (no Hub, no LLM), lock-guarded under its own mode
#   ("defer-source"; a held harvest lock refuses with RUN_EXIT_LOCKED),
#   standalone: exits after the action, composes with nothing else (like
#   --recover / --retire-source). --defer-note and --deferred-by are
#   REQUIRED non-blank, validated before any lock/DB/archive work: a
#   deferral without attributable rationale is not evidence.
# ---------------------------------------------------------------------------

DEFER_STATUS_PENDING = "pending-verification"
DEFER_PROVENANCE_SCHEMA = "deferred-source.v1"
_DEFER_DIR_NAME = "deferred"


def _defer_archive_slug(dataset_id: str, revision: str) -> str:
    """Archive filename stem: injective dataset slug + '@' + sanitized
    revision key. Both segments are _staging_stem/_sanitize_dataset_id
    sanitized (no separators, no Windows-hostile characters) AND every
    run of dots collapses to a single one, so no raw '..' can appear
    anywhere in the name — the injective '__<sha256(dataset_id)[:10]>'
    suffix keeps distinct ids distinct even after collapsing."""
    prefix = re.sub(r"\.+", ".", _staging_stem(dataset_id))
    rev = re.sub(r"\.+", ".", _sanitize_dataset_id(revision))
    return f"{prefix}@{rev}"


def _atomic_write_blob(path: Path, blob: bytes) -> None:
    """Binary atomic write — the view filter's discipline (sibling .tmp +
    flush + fsync + os.replace, zero translation), for raw archive
    bytes where _atomic_write_jsonl would re-serialize and lose byte
    identity."""
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_name(path.name + ".tmp")
    with open(tmp, "wb") as fh:
        fh.write(blob)
        fh.flush()
        os.fsync(fh.fileno())
    os.replace(tmp, path)


def _defer_archive_path(deferred_dir: Path, dataset_id: str, revision: str) -> Path:
    """Fresh (never-existing) archive path for one deferral event inside
    deferred_dir. Microsecond-precision UTC stamp; an exact-name clash
    (two events in the same microsecond — defensive) bumps a suffix.
    The construction guard asserts the result stays UNDER deferred/ for
    every input shape."""
    stamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%S%f")
    stem = _defer_archive_slug(dataset_id, revision)
    path = deferred_dir / f"{stem}__{stamp}Z.jsonl"
    bump = 1
    while path.exists():
        path = deferred_dir / f"{stem}__{stamp}Z-{bump}.jsonl"
        bump += 1
    if path.parent != deferred_dir or path.name != path.relative_to(deferred_dir).name:
        raise RuntimeError(
            f"DEFER archive path escaped the {_DEFER_DIR_NAME}/ directory: {path}"
        )
    return path


def _load_defer_duplicate_profile(path: Path, dataset_id: str) -> Dict[str, Any]:
    """Validate a DUP-CHECK-1 report for --defer-source ingestion and
    return its sources[dataset_id] block. Loud ValueError on: unreadable
    file, non-JSON, non-object, wrong schema/mode, a missing sources
    map, or the dataset not being a source. Nothing else runs before
    this (the caller validates pre-lock), so a failure costs nothing."""
    try:
        raw = path.read_text(encoding="utf-8")
    except OSError as exc:
        raise ValueError(f"--duplicate-report: cannot read {path} ({exc})") from exc
    try:
        report = json.loads(raw)
    except ValueError as exc:
        raise ValueError(f"--duplicate-report: {path} is not valid JSON ({exc})") from exc
    if not isinstance(report, dict):
        raise ValueError(f"--duplicate-report: {path} is not a JSON object report")
    if report.get("schema") != DUP_REPORT_SCHEMA_VERSION:
        raise ValueError(
            f"--duplicate-report: {path} carries schema {report.get('schema')!r},"
            f" expected {DUP_REPORT_SCHEMA_VERSION} (a DUP-CHECK-1 report)"
        )
    if report.get("mode") != "duplicate-report":
        raise ValueError(
            f"--duplicate-report: {path} carries mode {report.get('mode')!r},"
            ' expected "duplicate-report" (a DUP-CHECK-1 report)'
        )
    sources = report.get("sources")
    if not isinstance(sources, dict):
        raise ValueError(f"--duplicate-report: {path} carries no sources map")
    block = sources.get(dataset_id)
    if not isinstance(block, dict):
        known = sorted(sources)
        preview = ", ".join(known[:10]) + (", ..." if len(known) > 10 else "")
        raise ValueError(
            f"--duplicate-report: {path} has no sources[{dataset_id!r}] block"
            f" ({len(known)} source(s) present: {preview or 'none'})"
        )
    return block


def _recover_defer_ledger_from_orphan(
    state_db: HarvesterStateDB, deferred_dir: Path, dataset_id: str, category: str
) -> Optional[Dict[str, Any]]:
    """
    HARDEN-2 crash-window-B recovery (see the CRASH WINDOW paragraph
    above). A deferral that died AFTER the view rewrite and BEFORE the
    deferred_sources row leaves orphan provenance: the archive + sidecar
    stand on disk, the views hold no rows, the ledger holds no row. The
    caller has already established the no-rows/no-ledger half from its
    read-only plan; this scans <category>/deferred/ for sidecars that
    match (dataset_id, category) AND whose archive file still exists
    AND whose evidence fields are complete and well-formed (schema,
    non-blank revision/identity/note/UTC/status, non-negative integer
    counts and bytes, 64-hex sha) — re-recording the ledger FROM the
    newest such provenance (deferred_at, then filename, for
    determinism): every value comes verbatim from the sidecar, nothing
    is invented, and no new archive is written. Returns the provenance
    dict on success, None when there is nothing to recover (no
    candidates). A sidecar that matches the scope but is malformed is
    SKIPPED with a loud warning — a deferral is never "completed" from
    defective evidence. Idempotent: after a successful recovery the
    ledger row stands, so a repeat call lands on the normal no-op path.
    """
    if not deferred_dir.is_dir():
        return None
    candidates: List[Tuple[str, str, Dict[str, Any]]] = []
    rejected = 0
    for sidecar in sorted(deferred_dir.glob("*.jsonl.provenance.json")):
        try:
            prov = json.loads(sidecar.read_text(encoding="utf-8"))
        except (OSError, ValueError, RecursionError):
            rejected += 1
            continue
        if (
            not isinstance(prov, dict)
            or prov.get("schema") != DEFER_PROVENANCE_SCHEMA
            or prov.get("dataset_id") != dataset_id
            or prov.get("category") != category
        ):
            continue  # not this deferral's scope
        archive_path = prov.get("archive_path")
        blob = (
            Path(archive_path)
            if isinstance(archive_path, str) and archive_path.strip()
            else None
        )
        if blob is None or not blob.exists():
            rejected += 1  # scoped orphan whose preserved evidence is gone
            continue
        dup = prov.get("duplicate_profile")
        well_formed = all(
            isinstance(prov.get(key), str) and str(prov.get(key)).strip()
            for key in ("revision", "deferred_by", "note", "deferred_at", "status")
        ) and bool(re.fullmatch(r"[0-9a-f]{64}", str(prov.get("archive_sha256") or ""))) and all(
            isinstance(prov.get(key), int)
            and not isinstance(prov.get(key), bool)
            and prov.get(key) >= 0
            for key in ("rows_deferred_train", "rows_deferred_eval", "archive_bytes")
        ) and (dup is None or isinstance(dup, dict))
        if not well_formed:
            rejected += 1
            continue
        candidates.append((str(prov["deferred_at"]), sidecar.name, prov))
    if rejected:
        LOG.warning(
            f"DEFER {dataset_id} [{category}]: {rejected} orphan provenance sidecar(s)"
            " under the deferred/ directory are malformed, incomplete, or their archive"
            " is gone — NOT recording a ledger row from defective evidence (re-materialize"
            " the rows and re-defer, or repair the sidecar by hand)."
        )
    if not candidates:
        return None
    prov = max(candidates, key=lambda c: (c[0], c[1]))[2]
    state_db.set_deferred_source(
        dataset_id,
        category,
        str(prov["revision"]),
        prov["rows_deferred_train"],
        prov["rows_deferred_eval"],
        str(prov["archive_path"]),
        str(prov["archive_sha256"]),
        prov["archive_bytes"],
        prov.get("duplicate_profile"),
        str(prov["deferred_by"]),
        str(prov["note"]),
        str(prov["deferred_at"]),
        str(prov["status"]),
    )
    return prov


def _run_defer_source(
    args: argparse.Namespace, global_cfg: Dict[str, Any], target_cats: List[str]
) -> int:
    """
    --defer-source: move every (dataset, category) view row into a
    preserved deferred/ archive and record the pending-verification
    entry in the deferred_sources ledger (see the DEFER-UNVERIFIED-1
    block above). Offline, lock-guarded, idempotent, standalone; exits 0
    after the action (RUN_EXIT_LOCKED when another run holds the lock-
    file — nothing is moved then).
    """
    ds_id = str(args.defer_source).strip()
    note = str(args.defer_note or "").strip()
    deferred_by = str(args.deferred_by or "").strip()
    if not ds_id:
        raise ValueError("--defer-source requires a non-blank DATASET_ID")
    if not note:
        raise ValueError('--defer-source requires a non-blank --defer-note "<rationale>"')
    if not deferred_by:
        raise ValueError('--defer-source requires a non-blank --deferred-by "<identity>"')
    dup_arg = args.duplicate_report
    duplicate_profile: Optional[Dict[str, Any]] = None
    duplicate_report_path: Optional[str] = None
    if dup_arg is not None:
        if not isinstance(dup_arg, str):
            raise ValueError(
                "--defer-source takes a PATH with --duplicate-report (the bare"
                " flag form runs the standalone audit — it is not an input)"
            )
        duplicate_report_path = dup_arg
        duplicate_profile = _load_defer_duplicate_profile(Path(dup_arg), ds_id)
    lock_path = _run_lock_path(global_cfg)
    if not _acquire_run_lock(lock_path, "defer-source"):
        return RUN_EXIT_LOCKED
    state_db = HarvesterStateDB(global_cfg["state_db"])
    try:
        out_root = Path(global_cfg["output_dir"])
        total_deferred = 0
        recorded = 0
        for cat in target_cats:
            cat_dir = out_root / cat
            # HARDEN-2 step 1 — PLAN read-only. The survivor bytes, the
            # removed raw segments and the shas all come from this one
            # plan, so the archive/provenance evidence and the eventual
            # rewrite describe the identical state. No view byte has
            # changed yet.
            train_path = cat_dir / "train.jsonl"
            eval_path = cat_dir / "eval.jsonl"
            train_removed, train_shas, train_segments, train_survivors = (
                _plan_dataset_view_strip(train_path, ds_id)
            )
            eval_removed, eval_shas, eval_segments, eval_survivors = (
                _plan_dataset_view_strip(eval_path, ds_id)
            )
            removed = train_removed + eval_removed
            existing = state_db.get_deferred_source(ds_id, cat)
            if removed == 0 and existing is not None:
                # The idempotent no-op: the views already exclude the
                # dataset, the archive + ledger hold the event. Touch
                # nothing — the original evidence stands unchanged.
                LOG.info(
                    f"DEFER {ds_id} [{cat}]: already deferred"
                    f" ({existing['deferred_at']}, by {existing['deferred_by']},"
                    f" status {existing['status']}) — 0 row(s) moved,"
                    " archive and ledger unchanged (idempotent no-op)."
                )
                continue
            state_row = state_db.dataset_row(ds_id, cat)
            if removed == 0 and existing is None:
                # HARDEN-2 crash-window-B recovery: a prior run may have
                # died between the view rewrite and the ledger row,
                # leaving orphan provenance behind. If a well-formed
                # sidecar for exactly this (dataset, category) stands
                # with its archive, re-record the ledger FROM it — the
                # event completes with no new archive and nothing
                # invented. Only when there is no such orphan does the
                # historic skip/zero-row logic below apply.
                recovered = _recover_defer_ledger_from_orphan(
                    state_db, cat_dir / _DEFER_DIR_NAME, ds_id, cat
                )
                if recovered is not None:
                    moved_rows = (
                        recovered["rows_deferred_train"]
                        + recovered["rows_deferred_eval"]
                    )
                    LOG.info(
                        f"RECOVERED DEFER {ds_id} [{cat}]: a crashed run had"
                        f" already stripped {moved_rows} row(s) from the views"
                        " before the ledger row landed — deferred_sources"
                        " re-recorded from the orphan provenance"
                        f" ({Path(str(recovered['archive_path'])).name},"
                        f" {recovered['deferred_at']}, by"
                        f" {recovered['deferred_by']}); no new archive, views"
                        " untouched, every value taken from the sidecar."
                    )
                    recorded += 1
                    total_deferred += moved_rows
                    continue
                if state_row is None:
                    # The dataset contributes nothing to this category and the
                    # category knows it neither — recording a phantom archive
                    # would pollute the ledger; sweep-scope calls simply skip.
                    continue
                # else: state-known but viewless — the zero-row event path
                # below stands (no orphan was found to recover).
            row_shas = train_shas + eval_shas
            if state_row is not None:
                sha_key = _dataset_sha_key(state_row.get("sha"))
                revision_evidence = "state_row"
            elif row_shas:
                # The five blocked sources have NO state row: the single
                # distinct view-row sha IS the revision. Multiple
                # revisions: the sorted first is the display key, the
                # full set rides the provenance as view_revisions.
                sha_key = sorted(set(row_shas))[0]
                revision_evidence = "view_rows"
            else:
                sha_key = _dataset_sha_key(None)
                revision_evidence = "none"
            deferred_at = datetime.now(timezone.utc).isoformat()
            deferred_dir = cat_dir / _DEFER_DIR_NAME
            # HARDEN-2 step 2 — archive blob + provenance sidecar are
            # written BEFORE any view rewrite (steps 3/4 below): the
            # preserved evidence lands first, so window A is a benign
            # duplicate-archive case and window B is recoverable from
            # the sidecar. The blob and the line map are exactly the
            # planned removed segments from step 1.
            archive_path = _defer_archive_path(deferred_dir, ds_id, sha_key)
            archive_blob = b"".join(
                segment for _line, segment in (list(train_segments) + list(eval_segments))
            )
            _atomic_write_blob(archive_path, archive_blob)
            archive_sha256 = hashlib.sha256(archive_blob).hexdigest()
            history: List[Dict[str, Any]] = []
            if existing is not None:
                # Re-materialized rows: a NEW archive stands, the prior
                # one stays on disk and chains into deferral_history —
                # the whole event line is reconstructable.
                prior_sidecar = Path(str(existing["archive_path"]) + ".provenance.json")
                try:
                    prior = json.loads(prior_sidecar.read_text(encoding="utf-8"))
                    if isinstance(prior, dict) and isinstance(
                        prior.get("deferral_history"), list
                    ):
                        history.extend(prior["deferral_history"])
                except (OSError, ValueError):
                    pass
                history.append(
                    {
                        "archive_path": existing["archive_path"],
                        "archive_sha256": existing["archive_sha256"],
                        "archive_bytes": existing["archive_bytes"],
                        "rows_deferred_train": existing["rows_deferred_train"],
                        "rows_deferred_eval": existing["rows_deferred_eval"],
                        "deferred_at": existing["deferred_at"],
                        "status": existing["status"],
                    }
                )
            provenance = {
                "schema": DEFER_PROVENANCE_SCHEMA,
                "dataset_id": ds_id,
                "category": cat,
                "revision": sha_key,
                "revision_evidence": revision_evidence,
                "view_revisions": sorted(set(row_shas)),
                "rows_deferred_train": train_removed,
                "rows_deferred_eval": eval_removed,
                "removed_lines": [
                    {"view": "train.jsonl", "line": line} for line, _seg in train_segments
                ]
                + [
                    {"view": "eval.jsonl", "line": line} for line, _seg in eval_segments
                ],
                "archive_path": str(archive_path),
                "archive_sha256": archive_sha256,
                "archive_bytes": len(archive_blob),
                "duplicate_profile": duplicate_profile,
                "duplicate_profile_note": (
                    f"sources[{ds_id}] block of --duplicate-report {duplicate_report_path}"
                    if duplicate_profile is not None
                    else "--duplicate-report not supplied: duplicate counts are"
                    " unknown (null stored, nothing invented)"
                ),
                "deferred_by": deferred_by,
                "note": note,
                "deferred_at": deferred_at,
                "status": DEFER_STATUS_PENDING,
                "verification_attempts": [],
                "deferral_history": history,
                "harvester_version": HARVESTER_VERSION,
            }
            _atomic_write_json(
                Path(str(archive_path) + ".provenance.json"), provenance
            )
            # HARDEN-2 step 3 — the preserved evidence (archive blob +
            # provenance sidecar) is DURABLE now; only then rewrite the
            # views atomically with the planned survivor bytes. A None
            # survivor set means the plan removed nothing from that
            # file: it is NOT rewritten (same discipline as the strip
            # helper). A crash between this rewrite and the ledger row
            # below is window B — the re-run recovers from the orphan
            # provenance above.
            if train_survivors is not None:
                _atomic_write_blob(train_path, train_survivors)
            if eval_survivors is not None:
                _atomic_write_blob(eval_path, eval_survivors)
            # HARDEN-2 step 4 — the ledger row LAST.
            state_db.set_deferred_source(
                ds_id,
                cat,
                sha_key,
                train_removed,
                eval_removed,
                str(archive_path),
                archive_sha256,
                len(archive_blob),
                duplicate_profile,
                deferred_by,
                note,
                deferred_at,
                DEFER_STATUS_PENDING,
            )
            recorded += 1
            total_deferred += removed
            LOG.info(
                f"DEFERRED {ds_id} [{cat}] revision {sha_key}: moved"
                f" {train_removed} train + {eval_removed} eval row(s) into"
                f" {archive_path.name} — pending verification by later"
                " cross-source work; staging, sidecars, quarantine, revised"
                f" and the state rows untouched; recorded in deferred_sources"
                f" by {deferred_by}."
            )
        if recorded == 0:
            LOG.info(
                f"DEFER {ds_id}: nothing to defer in the scoped categories"
                f" ({len(target_cats)} checked — no view rows and no state row"
                " or a deferral already stands; the lever is idempotent)."
            )
        else:
            LOG.info(
                f"DEFER {ds_id}: {total_deferred} row(s) moved into preserved"
                f" archives across {recorded} category(ies). The next"
                " --export-check no longer counts the dataset as a"
                " contributor and surfaces the deferral as pending"
                " verification."
            )
    finally:
        state_db.close()
        _release_run_lock(lock_path)
    return 0


def _run_export_check(
    args: argparse.Namespace, global_cfg: Dict[str, Any], target_cats: List[str]
) -> int:
    """
    --export-check: run the strict export gate (P0-3) and write
    <output_dir>/export_gate_report.json. Read-only apart from the
    report file; lock-guarded so it never reads a corpus mid-harvest.
    """
    lock_path = _run_lock_path(global_cfg)
    if not _acquire_run_lock(lock_path, "export-check"):
        return RUN_EXIT_LOCKED
    try:
        state_db = HarvesterStateDB(global_cfg["state_db"])
        try:
            allowlist = _license_allowlist_from_config(global_cfg.get("license_allowlist"))
            report, all_resolved = build_export_gate_report(
                Path(global_cfg["output_dir"]), state_db, target_cats, allowlist
            )
        finally:
            state_db.close()
        report_path = Path(global_cfg["output_dir"]) / "export_gate_report.json"
        report_path.parent.mkdir(parents=True, exist_ok=True)
        _atomic_write_json(report_path, report)
        LOG.info(
            f"Export gate: {report['contributors_total']} contributor(s),"
            f" {report['contributors_blocked']} blocked, {report['rows_considered']}"
            f" row(s) considered -> {report_path}"
        )
        if report["retired_sources"]:
            # SRC-RETIRE-1: retirements are visible on the console too —
            # a blocked/allowed verdict list alone would silently omit
            # the excluded sources from the operator's view.
            LOG.info(
                f"Export gate: {len(report['retired_sources'])} retired source(s)"
                " recorded in the ledger (report retired_sources section)."
            )
        if report["deferred_sources"]:
            # DEFER-UNVERIFIED-1: the same visibility rule for deferrals —
            # they do not gate, so without this line the console would
            # show a clean gate that silently owes verification work.
            LOG.info(
                f"Export gate: {len(report['deferred_sources'])} deferred source(s)"
                " pending verification (report deferred_sources section)."
            )
        if not all_resolved:
            for cat in sorted(report["categories"]):
                cat_report = report["categories"][cat]
                # F1: view failures are reported at the category/view
                # level, before the per-contributor verdicts.
                for failure in cat_report.get("view_failures", []):
                    line = failure.get("line")
                    LOG.warning(
                        f"EXPORT-VIEW-FAIL [{cat}] {failure['view']}"
                        + (f" line {line}" if line is not None else "")
                        + f": {failure['reason']}"
                    )
                for entry in cat_report["contributors"]:
                    if entry["verdict"] != "ALLOWED":
                        LOG.warning(
                            f"EXPORT-BLOCKED {entry['dataset_id']} [{cat}]"
                            f" revision {entry['revision']}: {entry['verdict']}"
                            f"/{entry['reason']} ({entry['rows']} row(s))"
                        )
            return RUN_EXIT_EXPORT_BLOCKED
        return 0
    finally:
        _release_run_lock(lock_path)


# ---------------------------------------------------------------------------
# DUP-CHECK-1 — the READ-ONLY DUPLICATE AUDIT (--duplicate-report).
#
# The promotion review needs duplicated CONTENT measured across the
# materialized corpus — within a source, across sources (including the
# unverified/blocked ones), and across categories — without touching
# anything but the report file. Four classes:
#
#   exact_record  identical full-record objects, keyed on the canonical
#                 sorted-key JSON of the row as stored (exact).
#   target        identical full_code strings (exact).
#   header        identical non-blank header strings (exact; a row whose
#                 header is absent/blank participates in no header group —
#                 an empty header is not a collision).
#   near          MinHash/LSH Jaccard ESTIMATE over 4-token shingles of
#                 full_code at the configured threshold (default 0.9).
#                 Parameters mirror qa_qc/near_dup_measure.py (64 hashes,
#                 16 bands x 4 rows, blake2b, bucket cap 60) — adapted
#                 into the module, stdlib only. Near counts are an
#                 estimate: LSH can miss pairs whose similarity sits near
#                 or below the threshold, and oversized buckets are
#                 skipped; the scan block records candidate pairs,
#                 bucket-cap skips and truncation honestly. exact_record /
#                 target / header counts are exact.
#
# Classes overlap by design: every exact_record duplicate is also a target
# duplicate (same code), and every target duplicate is a near pair at
# similarity 1.0 (subject to LSH recall). Pair classes are counted
# independently; do not sum them.
#
# The read model is the export gate's `_scan_gate_view`: an absent view =
# 0 rows, an empty readable view = 0 rows, and unparseable / non-object /
# unusable-field lines are SKIPPED and counted in the scan block — never
# silently treated as records. Only rows the gate could export (usable
# source + revision fields) are audited. The audit never opens the state
# DB, never touches staging/quarantine, and makes no network/LLM calls;
# it runs under the run lock (own mode "duplicate-report") so it can
# never read a corpus mid-harvest. Output is deterministic: two runs over
# the same bytes produce byte-identical JSON (no wall-clock fields).
# ---------------------------------------------------------------------------
DUP_REPORT_SCHEMA_VERSION = 1
DUP_CLASSES = ("exact_record", "target", "header", "near")
DUP_EXAMPLE_CAP = 10
DUP_THRESHOLD_DEFAULT = 0.9
DUP_PAIR_SPLITS = (
    "same_source_same_split",
    "same_source_cross_split",
    "cross_source_same_split",
    "cross_source_cross_split",
)
# Near-dup MinHash/LSH parameters — the reference is qa_qc/near_dup_measure.py.
NEAR_HASHES = 64
NEAR_BANDS = 16
NEAR_ROWS_PER_BAND = 4  # NEAR_BANDS * NEAR_ROWS_PER_BAND == NEAR_HASHES
NEAR_SHINGLE_TOKENS = 4
NEAR_BUCKET_CAP = 60
NEAR_CANDIDATE_PAIR_CAP = 2_000_000
_DUP_TOKEN_RE = re.compile(r"[A-Za-z_]\w*|\d+|[^\s\w]")


def _dup_digest(text: str) -> str:
    """Stable short content identity for report examples: blake2b-128 hex
    of the UTF-8 text (surrogatepass so a lone surrogate decoded from a
    \\udXXX escape in a view line cannot kill the digest). Deterministic
    across runs and interpreters — no hash randomization is consulted."""
    return hashlib.blake2b(
        text.encode("utf-8", "surrogatepass"), digest_size=16
    ).hexdigest()


def _canonical_record_json(rec: Dict[str, Any]) -> str:
    """The exact_record key: canonical sorted-key JSON of the row as
    stored (ensure_ascii=False, like the writers)."""
    return json.dumps(rec, sort_keys=True, ensure_ascii=False)


def _near_signature(code: str) -> Tuple[Tuple[int, ...], int]:
    """
    Deterministic MinHash signature of one full_code, same construction as
    qa_qc/near_dup_measure.py: 4-token shingles (tokenize-ish regex; a code
    with fewer than 5 tokens degrades to its whole stripped text), each
    shingle hashed once per permutation as blake2b(f"{k}|{shingle}") over
    64 permutations, the per-permutation MIN kept. The min is order-free
    and the hash content-only, so set-iteration order and PYTHONHASHSEED
    cannot leak into the result. Returns (signature, shingle_count).
    """
    tokens = _DUP_TOKEN_RE.findall(code)
    if len(tokens) < NEAR_SHINGLE_TOKENS + 1:
        tokens = [code.strip()]
    shingles = {
        " ".join(tokens[i:i + NEAR_SHINGLE_TOKENS])
        for i in range(max(1, len(tokens) - NEAR_SHINGLE_TOKENS + 1))
    }
    encoded = [s.encode("utf-8", "surrogatepass") for s in shingles]
    prefixes = [f"{k}|".encode("ascii") for k in range(NEAR_HASHES)]
    mins: List[Optional[int]] = [None] * NEAR_HASHES
    for shingle_bytes in encoded:
        for k in range(NEAR_HASHES):
            value = int.from_bytes(
                hashlib.blake2b(prefixes[k] + shingle_bytes, digest_size=8).digest(), "big"
            )
            if mins[k] is None or value < mins[k]:
                mins[k] = value
    return tuple(m if m is not None else 0 for m in mins), len(shingles)


def _near_estimate(sig_a: Tuple[int, ...], sig_b: Tuple[int, ...]) -> float:
    """MinHash Jaccard estimate: fraction of agreeing coordinates."""
    return sum(1 for x, y in zip(sig_a, sig_b) if x == y) / float(NEAR_HASHES)


def _dup_row_ref(row: Dict[str, Any]) -> Dict[str, Any]:
    """Bounded location identity of one scanned row in report examples."""
    return {
        "category": row["category"],
        "split": row["split"],
        "line": row["line"],
        "source": row["source"],
    }


def _dup_split_key() -> Dict[str, int]:
    return {name: 0 for name in DUP_PAIR_SPLITS}


def _dup_class_block() -> Dict[str, Any]:
    return {
        "groups": 0,
        "pairs": 0,
        "rows_with_duplicates": 0,
        "pair_split": _dup_split_key(),
        "examples": [],
    }


def _dup_split_from_groups(groups: List[List[int]], rows: List[Dict[str, Any]]) -> Tuple[int, Dict[str, int]]:
    """
    Inclusion-exclusion split of ALL pairs inside every equivalence group
    (members sorted; an exact-class group induces a complete pair set):
    returns (pairs, pair_split). Counts are exact without enumerating
    pairs — a 10k-row group costs O(group), not O(group^2).
    """
    pairs = 0
    split = _dup_split_key()
    for members in groups:
        g = len(members)
        if g < 2:
            continue
        pairs += g * (g - 1) // 2
        by_cell: Dict[Tuple[str, str], int] = {}
        by_source: Dict[str, int] = {}
        by_split: Dict[str, int] = {}
        for i in members:
            cell = (rows[i]["source"], rows[i]["split"])
            by_cell[cell] = by_cell.get(cell, 0) + 1
            by_source[rows[i]["source"]] = by_source.get(rows[i]["source"], 0) + 1
            by_split[rows[i]["split"]] = by_split.get(rows[i]["split"], 0) + 1
        same_source = sum(n * (n - 1) // 2 for n in by_source.values())
        same_split = sum(n * (n - 1) // 2 for n in by_split.values())
        both_same = sum(n * (n - 1) // 2 for n in by_cell.values())
        split["same_source_same_split"] += both_same
        split["same_source_cross_split"] += same_source - both_same
        split["cross_source_same_split"] += same_split - both_same
        split["cross_source_cross_split"] += g * (g - 1) // 2 - same_source - same_split + both_same
    return pairs, split


def _aggregate_exact_class(
    rows: List[Dict[str, Any]],
    key_of: Any,
    cats_all: List[str],
) -> Dict[str, Any]:
    """
    Aggregate one EXACT class (key_of(row) -> Optional[str]; None means
    the row cannot participate in this class). Duplicate groups induce a
    COMPLETE pair set, so every count below is exact without pair
    enumeration; example lists are capped (DUP_EXAMPLE_CAP) and traverse
    the groups in a fixed order (sorted member lists, then sorted keys)
    with early exit. Examples carry the group key's blake2b digest so a
    reviewer can grep the shared content out of the views without the
    report embedding the content itself.
    """
    groups_by_key: Dict[str, List[int]] = {}
    for i, row in enumerate(rows):
        key = key_of(row)
        if key is None:
            continue
        groups_by_key.setdefault(key, []).append(i)
    dup_groups = sorted(
        (tuple(sorted(members)), key) for key, members in groups_by_key.items()
        if len(members) > 1
    )
    involved = {i for members, _key in dup_groups for i in members}
    pairs, pair_split = _dup_split_from_groups([members for members, _key in dup_groups], rows)
    per_category: Dict[str, Any] = {cat: _dup_class_block() for cat in cats_all}
    per_source: Dict[str, Dict[str, int]] = {}
    source_involved: Dict[str, set] = {}
    for members, _key in dup_groups:
        by_cat: Dict[str, List[int]] = {}
        by_source: Dict[str, int] = {}
        for i in members:
            by_cat.setdefault(rows[i]["category"], []).append(i)
            by_source[rows[i]["source"]] = by_source.get(rows[i]["source"], 0) + 1
        for src, n in by_source.items():
            entry = per_source.setdefault(src, {"internal": 0, "cross_source": 0})
            entry["internal"] += n * (n - 1) // 2
            entry["cross_source"] += n * (len(members) - n)
            source_involved.setdefault(src, set()).update(
                i for i in members if rows[i]["source"] == src
            )
        for cat, cat_members in sorted(by_cat.items()):
            if len(cat_members) < 2:
                continue
            block = per_category[cat]
            cat_pairs, cat_split = _dup_split_from_groups([cat_members], rows)
            block["groups"] += 1
            block["pairs"] += cat_pairs
            block["rows_with_duplicates"] += len(cat_members)
            for name, count in cat_split.items():
                block["pair_split"][name] += count
    global_examples: List[Dict[str, Any]] = []
    cat_examples: Dict[str, List[Dict[str, Any]]] = {cat: [] for cat in cats_all}
    cross_examples: List[Dict[str, Any]] = []

    def _example_lists_full() -> bool:
        return (
            len(global_examples) >= DUP_EXAMPLE_CAP
            and len(cross_examples) >= DUP_EXAMPLE_CAP
            and all(len(v) >= DUP_EXAMPLE_CAP for v in cat_examples.values())
        )

    for members, key in dup_groups:
        if _example_lists_full():
            break
        for ia in range(len(members)):
            for ib in range(ia + 1, len(members)):
                a, b = members[ia], members[ib]
                ref = {"key_digest": _dup_digest(key),
                       "a": _dup_row_ref(rows[a]), "b": _dup_row_ref(rows[b])}
                if len(global_examples) < DUP_EXAMPLE_CAP:
                    global_examples.append(ref)
                if rows[a]["category"] == rows[b]["category"]:
                    bucket = cat_examples[rows[a]["category"]]
                    if len(bucket) < DUP_EXAMPLE_CAP:
                        bucket.append(ref)
                elif len(cross_examples) < DUP_EXAMPLE_CAP:
                    cross_examples.append(ref)
                if _example_lists_full():
                    break
            if _example_lists_full():
                break
    for cat in cats_all:
        per_category[cat]["examples"] = cat_examples[cat]
    return {
        "groups": len(dup_groups),
        "pairs": pairs,
        "rows_with_duplicates": len(involved),
        "pair_split": pair_split,
        "examples": global_examples,
        "involved": involved,
        "per_category": per_category,
        "per_source": per_source,
        "source_involved": source_involved,
        "cross_category_pairs": pairs - sum(
            b["pairs"] for b in per_category.values()
        ),
        "cross_category_examples": cross_examples,
    }


def _aggregate_near_class(
    rows: List[Dict[str, Any]],
    near_pairs: List[Tuple[int, int, float]],
    near_meta: Dict[str, Any],
    cats_all: List[str],
) -> Dict[str, Any]:
    """
    Aggregate the NEAR class from its verified candidate pairs
    ((a, b, estimated_jaccard), a < b in global row order). `groups` is
    the number of connected components (union-find over the pair edges)
    with >= 2 rows; `pairs` stays the explicitly verified pair list
    (near is an ESTIMATE — see near_meta and scan.near). Every pair gets
    the same split / per-category / per-source classification as the
    exact classes; example lists carry the estimated similarity, capped
    and ordered by (-similarity, a, b) for determinism.
    """
    parent: Dict[int, int] = {}

    def find(p: Dict[int, int], x: int) -> int:
        while p[x] != x:
            p[x] = p[p[x]]
            x = p[x]
        return x

    def union(p: Dict[int, int], a: int, b: int) -> None:
        p.setdefault(a, a)
        p.setdefault(b, b)
        ra, rb = find(p, a), find(p, b)
        if ra != rb:
            p[max(ra, rb)] = min(ra, rb)

    for a, b, _sim in near_pairs:
        union(parent, a, b)
    comps: Dict[int, int] = {}
    for node in parent:
        root = find(parent, node)
        comps[root] = comps.get(root, 0) + 1

    pair_split = _dup_split_key()
    per_category: Dict[str, Any] = {cat: _dup_class_block() for cat in cats_all}
    cat_parent: Dict[str, Dict[int, int]] = {cat: {} for cat in cats_all}
    per_source: Dict[str, Dict[str, int]] = {}
    source_involved: Dict[str, set] = {}
    cross_examples: List[Dict[str, Any]] = []
    involved: set = set()
    for a, b, _sim in near_pairs:
        involved.add(a)
        involved.add(b)
        same_source = rows[a]["source"] == rows[b]["source"]
        same_split = rows[a]["split"] == rows[b]["split"]
        if same_source:
            pair_split["same_source_same_split" if same_split else "same_source_cross_split"] += 1
        else:
            pair_split["cross_source_same_split" if same_split else "cross_source_cross_split"] += 1
        if rows[a]["category"] == rows[b]["category"]:
            block = per_category[rows[a]["category"]]
            union(cat_parent[rows[a]["category"]], a, b)
            if same_source:
                block["pair_split"]["same_source_same_split" if same_split else "same_source_cross_split"] += 1
            else:
                block["pair_split"]["cross_source_same_split" if same_split else "cross_source_cross_split"] += 1
            block["pairs"] += 1
        else:
            if len(cross_examples) < DUP_EXAMPLE_CAP:
                cross_examples.append(
                    {"estimated_jaccard": round(_sim, 6), "a": _dup_row_ref(rows[a]),
                     "b": _dup_row_ref(rows[b])}
                )
        src_a, src_b = rows[a]["source"], rows[b]["source"]
        source_involved.setdefault(src_a, set()).add(a)
        source_involved.setdefault(src_b, set()).add(b)
        per_source.setdefault(src_a, {"internal": 0, "cross_source": 0})
        per_source.setdefault(src_b, {"internal": 0, "cross_source": 0})
        if src_a == src_b:
            per_source[src_a]["internal"] += 1
        else:
            per_source[src_a]["cross_source"] += 1
            per_source[src_b]["cross_source"] += 1
    for cat in cats_all:
        block = per_category[cat]
        p = cat_parent[cat]
        roots: Dict[int, int] = {}
        for node in p:
            roots[find(p, node)] = roots.get(find(p, node), 0) + 1
        block["groups"] = sum(1 for count in roots.values() if count > 1)
        block["rows_with_duplicates"] = len(p)
    examples = [
        {"estimated_jaccard": round(sim, 6), "a": _dup_row_ref(rows[a]),
         "b": _dup_row_ref(rows[b])}
        for a, b, sim in sorted(near_pairs, key=lambda p: (-p[2], p[0], p[1]))[:DUP_EXAMPLE_CAP]
    ]
    cat_examples: Dict[str, List[Dict[str, Any]]] = {cat: [] for cat in cats_all}
    for a, b, sim in sorted(near_pairs, key=lambda p: (-p[2], p[0], p[1])):
        if rows[a]["category"] == rows[b]["category"]:
            bucket = cat_examples[rows[a]["category"]]
            if len(bucket) < DUP_EXAMPLE_CAP:
                bucket.append(
                    {"estimated_jaccard": round(sim, 6), "a": _dup_row_ref(rows[a]),
                     "b": _dup_row_ref(rows[b])}
                )
    for cat in cats_all:
        per_category[cat]["examples"] = cat_examples[cat]
    return {
        "groups": sum(1 for count in comps.values() if count > 1),
        "pairs": len(near_pairs),
        "rows_with_duplicates": len(involved),
        "pair_split": pair_split,
        "examples": examples,
        "involved": involved,
        "per_category": per_category,
        "per_source": per_source,
        "source_involved": source_involved,
        "cross_category_pairs": len(near_pairs) - sum(
            b["pairs"] for b in per_category.values()
        ),
        "cross_category_examples": cross_examples,
        "near_meta": near_meta,
    }


def build_duplicate_report(
    out_dir: Path,
    categories: List[str],
    threshold: float,
    requested_category: Optional[str] = None,
) -> Dict[str, Any]:
    """
    DUP-CHECK-1: scan the materialized <out_dir>/<category>/{train,eval}.
    jsonl views for `categories` and build the duplicate report dict
    (the caller writes it atomically). Read-only apart from the scan: no
    state DB, no network, no LLM, no corpus/state/staging/quarantine
    writes. Deterministic: no wall-clock fields; every list is sorted in
    a stable order; hashing is content-only (blake2b).

    Pair accounting: category blocks count pairs whose BOTH rows live in
    that category; the top-level totals count every in-scope pair; the
    cross_category block counts pairs whose rows live in different
    scanned categories (0 with available=False for a single-category
    scope). A source's `internal` counts pairs with both rows in that
    source, `cross_source` counts pairs with exactly one row in it;
    `unique_rows` are the source's rows involved in NO pair of ANY class.
    """
    rows: List[Dict[str, Any]] = []
    skipped_reasons: Dict[str, int] = {}
    views_read = 0
    absent_views = 0
    empty_views = 0
    for cat in sorted(categories):
        for split in ("train", "eval"):
            view = out_dir / cat / f"{split}.jsonl"
            if not view.exists():
                absent_views += 1
                continue
            found, failures = _scan_gate_view(view)
            views_read += 1
            try:
                if not found and view.stat().st_size == 0:
                    empty_views += 1
            except OSError:
                pass
            for line_no, rec in found:
                code = rec.get("full_code")
                if not isinstance(code, str):
                    code = ""
                header = rec.get("header")
                rows.append({
                    "category": cat,
                    "split": split,
                    "line": line_no,
                    "source": str(rec.get("source_dataset")),
                    "code": code,
                    "header": header if isinstance(header, str) and header.strip() else None,
                    "record_json": _canonical_record_json(rec),
                })
            for failure in failures:
                if failure.get("line") is None:
                    continue
                reason = str(failure.get("reason"))
                skipped_reasons[reason] = skipped_reasons.get(reason, 0) + 1

    # --- near-dup: MinHash signatures + LSH candidates + estimate check.
    signatures: List[Tuple[int, ...]] = []
    for row in rows:
        sig, _shingles = _near_signature(row["code"])
        signatures.append(sig)
    buckets: Dict[Tuple[int, Tuple[int, ...]], List[int]] = {}
    for i, sig in enumerate(signatures):
        for band in range(NEAR_BANDS):
            key = (band, sig[band * NEAR_ROWS_PER_BAND:(band + 1) * NEAR_ROWS_PER_BAND])
            buckets.setdefault(key, []).append(i)
    candidates: set = set()
    buckets_over_cap = 0
    candidates_truncated = False
    for ids in buckets.values():
        if len(ids) < 2:
            continue
        if len(ids) > NEAR_BUCKET_CAP:
            buckets_over_cap += 1
            continue
        for ia in range(len(ids)):
            for ib in range(ia + 1, len(ids)):
                candidates.add((ids[ia], ids[ib]))
    if len(candidates) > NEAR_CANDIDATE_PAIR_CAP:
        candidates = set(sorted(candidates)[:NEAR_CANDIDATE_PAIR_CAP])
        candidates_truncated = True
    near_pairs: List[Tuple[int, int, float]] = []
    for a, b in sorted(candidates):
        sim = _near_estimate(signatures[a], signatures[b])
        if sim >= threshold:
            near_pairs.append((a, b, sim))
    near_meta = {
        "estimated": True,
        "hashes": NEAR_HASHES,
        "bands": NEAR_BANDS,
        "rows_per_band": NEAR_ROWS_PER_BAND,
        "shingle_tokens": NEAR_SHINGLE_TOKENS,
        "bucket_cap": NEAR_BUCKET_CAP,
        "buckets": len(buckets),
        "buckets_skipped_over_cap": buckets_over_cap,
        "candidate_pairs": len(candidates),
        "candidate_cap": NEAR_CANDIDATE_PAIR_CAP,
        "candidates_truncated": candidates_truncated,
        "verified_pairs": len(near_pairs),
        "note": "near counts are a MinHash/LSH estimate: candidate pairs"
        " above the bucket cap and LSH-missed pairs are not verified, so"
        " `near` is a lower bound on true pairs >= threshold; similarity"
        " is coordinate agreement over 64 hashes.",
    }

    cats_all = sorted(categories)
    aggregates = {
        "exact_record": _aggregate_exact_class(rows, lambda row: row["record_json"], cats_all),
        "target": _aggregate_exact_class(rows, lambda row: row["code"], cats_all),
        "header": _aggregate_exact_class(rows, lambda row: row["header"], cats_all),
        "near": _aggregate_near_class(rows, near_pairs, near_meta, cats_all),
    }

    categories_block: Dict[str, Any] = {}
    for cat in cats_all:
        cat_rows = [row for row in rows if row["category"] == cat]
        categories_block[cat] = {
            "rows": len(cat_rows),
            "train": sum(1 for row in cat_rows if row["split"] == "train"),
            "eval": sum(1 for row in cat_rows if row["split"] == "eval"),
            "classes": {
                cls: {
                    key: aggregates[cls]["per_category"][cat][key]
                    for key in ("groups", "pairs", "rows_with_duplicates", "pair_split", "examples")
                }
                for cls in DUP_CLASSES
            },
        }

    sources = sorted({row["source"] for row in rows})
    sources_block: Dict[str, Any] = {}
    involved_any: set = set()
    for agg in aggregates.values():
        involved_any.update(agg["involved"])
    for src in sources:
        src_indices = {i for i, row in enumerate(rows) if row["source"] == src}
        sources_block[src] = {
            "rows": len(src_indices),
            "train": sum(1 for i in src_indices if rows[i]["split"] == "train"),
            "eval": sum(1 for i in src_indices if rows[i]["split"] == "eval"),
            "rows_with_duplicates": {
                cls: len(agg["source_involved"].get(src, ())) for cls, agg in aggregates.items()
            },
            "internal": {
                cls: agg["per_source"].get(src, {}).get("internal", 0)
                for cls, agg in aggregates.items()
            },
            "cross_source": {
                cls: agg["per_source"].get(src, {}).get("cross_source", 0)
                for cls, agg in aggregates.items()
            },
            "unique_rows": len(src_indices - involved_any),
        }

    totals_classes: Dict[str, Any] = {}
    for cls in DUP_CLASSES:
        agg = aggregates[cls]
        totals_classes[cls] = {
            "groups": agg["groups"],
            "pairs": agg["pairs"],
            "rows_with_duplicates": agg["rows_with_duplicates"],
            "pair_split": agg["pair_split"],
            "examples": agg["examples"],
        }
    cross_category = {
        "available": len(cats_all) > 1,
        "pairs": {cls: aggregates[cls]["cross_category_pairs"] for cls in DUP_CLASSES},
        "examples": {cls: aggregates[cls]["cross_category_examples"] for cls in DUP_CLASSES},
        "note": "pairs whose two rows live in different scanned categories"
        + (" (fewer than two categories in scope: cross-category pairs are 0/N/A)"
           if len(cats_all) <= 1 else
           " (included in totals, excluded from the category blocks)"),
    }

    return {
        "schema": DUP_REPORT_SCHEMA_VERSION,
        "mode": "duplicate-report",
        "harvester_version": HARVESTER_VERSION,
        "threshold": threshold,
        "scope": {
            "requested_category": requested_category,
            "categories": cats_all,
        },
        "classes": list(DUP_CLASSES),
        "semantics": {
            "exact_record": "canonical sorted-key JSON of the whole stored row (exact)",
            "target": "identical full_code string (exact; a missing/non-string"
            " full_code reads as the empty string, so such rows group together)",
            "header": "identical non-blank header string (exact; rows without a"
            " non-blank header string participate in no header group)",
            "near": "MinHash/LSH Jaccard estimate over 4-token full_code shingles"
            " >= threshold (estimated; see scan.near)",
            "classes_overlap": "every exact_record pair is also a target pair; every"
            " target pair is a near pair at similarity 1.0 (subject to LSH recall);"
            " counts are per class and must not be summed",
            "pair_scope": "category blocks count pairs with both rows in the category;"
            " totals count every in-scope pair; cross_category counts boundary pairs",
            "read_model": "_scan_gate_view: only rows with usable source/revision"
            " fields are audited; skipped lines are counted in scan.skipped_lines",
        },
        "categories": categories_block,
        "sources": sources_block,
        "cross_category": cross_category,
        "totals": {
            "rows": len(rows),
            "categories": len(cats_all),
            "sources": len(sources),
            "classes": totals_classes,
        },
        "scan": {
            "rows": len(rows),
            "sources": len(sources),
            "views_read": views_read,
            "absent_views": absent_views,
            "empty_views": empty_views,
            "skipped_lines": sum(skipped_reasons.values()),
            "skipped_reasons": {k: skipped_reasons[k] for k in sorted(skipped_reasons)},
            "near": near_meta,
        },
    }


def _run_duplicate_report(
    args: argparse.Namespace, global_cfg: Dict[str, Any], target_cats: List[str]
) -> int:
    """
    --duplicate-report: scan the materialized train/eval views for the
    scoped categories and write <output_dir>/duplicate_report.json
    atomically (sibling .tmp + fsync + os.replace via _atomic_write_json).
    Read-only apart from the report file — the state DB is never opened,
    staging/quarantine/corpus views are never written, no network/LLM
    call is made. Lock-guarded under its own mode name ("duplicate-report")
    so it never reads a corpus mid-harvest; RUN_EXIT_LOCKED (2) when
    another run holds the lock (and NO report is written). Exits 0 after
    writing; composes with nothing else (like --export-check).
    """
    lock_path = _run_lock_path(global_cfg)
    if not _acquire_run_lock(lock_path, "duplicate-report"):
        return RUN_EXIT_LOCKED
    try:
        out_dir = Path(global_cfg["output_dir"])
        report = build_duplicate_report(
            out_dir, target_cats, args.duplicate_threshold,
            requested_category=args.category,
        )
        report_path = out_dir / "duplicate_report.json"
        report_path.parent.mkdir(parents=True, exist_ok=True)
        _atomic_write_json(report_path, report)
        classes = report["totals"]["classes"]
        LOG.info(
            f"Duplicate audit: {report['totals']['rows']} row(s),"
            f" {report['totals']['sources']} source(s),"
            f" {report['totals']['categories']} category(ies):"
            f" exact_record {classes['exact_record']['pairs']} pair(s),"
            f" target {classes['target']['pairs']},"
            f" header {classes['header']['pairs']},"
            f" near {classes['near']['pairs']} (threshold {report['threshold']})"
            f" -> {report_path}"
        )
        return 0
    finally:
        _release_run_lock(lock_path)


# ---------------------------------------------------------------------------
# DBF-G4-RELEASE-GATE (design record
# handoffs/DBF-G4-RELEASE-GATE_design.md; agreement row G4 of
# CA_DATABASE_FINALIZATION_HANDOFF.md): the whole-view release gate plus
# the frozen-subset builder.
#
# The G4 defect class: an approved-contributor list alone does not remove
# rows from the materialized views, so "route completed" could coexist
# with export-check exit 3. Closure: release ONLY a frozen package whose
# full intended views pass the export gate with exit 0, reconcile exactly
# to the reviewed contributors and nonempty counts, carry verified
# private-internal destination scope, and hold split integrity across
# the EXACT submitted bytes.
#
# Two standalone action levers, dispatched in run()'s pre-work window
# immediately after _lever_guard and BEFORE the --config read (the
# release spec is self-contained JSON; categories.yaml is never
# required/read for them):
#   --release-build SPEC.json  build the frozen package from a source
#                              candidate named in the spec (consistent
#                              state-DB backup + approved-only view rows
#                              + byte-exact staging/provenance + redacted
#                              release_config.yaml + manifest), then run
#                              the release gate on it and return its
#                              exit code;
#   --release-gate SPEC.json   read-only verification of an existing
#                              frozen package (the package state DB is
#                              COPIED to a temp file before
#                              HarvesterStateDB opens it — the gate
#                              never mutates package_dir).
#
# Exit codes: 0 gate passed; RUN_EXIT_EXPORT_BLOCKED (3) blocked receipt
# written with sorted machine-readable issues; RUN_EXIT_LOCKED (2)
# build-only (source run lock held, nothing built). Spec/precondition/
# input faults are bounded single-line ValueErrors in the existing
# pre-work idiom (nothing created, nothing written).
#
# Falsification anchors: the six "DBF-G4-RELEASE-GATE anchor X" comments
# below are the unique mutation sites pinned by tests/test_release_gate.py's
# copy-based mutants (a)-(f); they must stay one-per-module and attached
# to their statement.
# ---------------------------------------------------------------------------
RELEASE_SPEC_SCHEMA_VERSION = 1
RELEASE_MANIFEST_SCHEMA_VERSION = 1
RELEASE_DESTINATION_SCOPE = "private-internal"
RELEASE_GATE_MODE = "release-gate"
_RELEASE_MANIFEST_NAME = "release_package_manifest.json"
_RELEASE_CONFIG_NAME = "release_config.yaml"
_RELEASE_DB_NAME = "harvester_state.db"
_RELEASE_OUT_DIR_NAME = "harvested_datasets"
_RELEASE_VIEW_NAMES = ("train.jsonl", "eval.jsonl")
_RELEASE_HEX64_RE = re.compile(r"^[0-9a-f]{64}$")


def _release_atomic_write_text(path: Path, text: str) -> None:
    """DBF-G4: the R-9 atomic write discipline (temp + fsync + os.replace,
    UTF-8 with LF line endings) for the package's yaml/json hand-written
    documents."""
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_name(path.name + ".tmp")
    with open(tmp, "w", encoding="utf-8", newline="\n") as fh:
        fh.write(text)
        fh.flush()
        os.fsync(fh.fileno())
    os.replace(tmp, path)


def _release_atomic_write_json(path: Path, payload: Dict[str, Any]) -> None:
    """DBF-G4: atomic JSON document write for the release manifest and the
    release receipt — indent-2, allow_nan=False (RFC 8259 §6, the same
    interchange grammar the strict gate enforces on the views), LF, and
    deterministic key order (the dict's insertion order is the document
    order; both writers construct their payloads in the documented field
    order)."""
    _release_atomic_write_text(path, json.dumps(payload, indent=2, allow_nan=False) + "\n")


def _release_write_view(path: Path, records: List[Dict[str, Any]]) -> None:
    """DBF-G4: atomic JSONL write for a package view. Each record is the
    PARSED source row re-serialized without NaN (the strict scan already
    rejects nonstandard literals, so allow_nan=False is a belt-and-braces
    guarantee, not a second parser)."""
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_name(path.name + ".tmp")
    with open(tmp, "w", encoding="utf-8", newline="\n") as fh:
        for rec in records:
            fh.write(json.dumps(rec, ensure_ascii=False, allow_nan=False) + "\n")
        fh.flush()
        os.fsync(fh.fileno())
    os.replace(tmp, path)


def _load_release_spec(spec_path: str, *, for_build: bool) -> Dict[str, Any]:
    """DBF-G4: strict load + validation of a release spec (E2). Every
    violation is a bounded single-line ValueError naming the field path;
    nothing is created or written by the caller on the way out. Returns
    the normalized spec (paths as Paths, expected-view-hash and pin
    defaults applied, `source_config` present only in build mode)."""
    if not isinstance(spec_path, str) or not spec_path.strip():
        raise ValueError("release spec path must be a non-empty string")
    path = Path(spec_path)
    try:
        raw = json.loads(path.read_text(encoding="utf-8"))
    except FileNotFoundError:
        raise ValueError(f"release spec not found: {spec_path}")
    except (OSError, UnicodeDecodeError, json.JSONDecodeError) as exc:
        raise ValueError(
            f"release spec unreadable or invalid JSON: {spec_path}"
            f" ({type(exc).__name__})"
        )
    if not isinstance(raw, dict):
        raise ValueError(f"release spec must be a JSON object: {spec_path}")
    allowed = {
        "schema_version", "destination_scope", "categories",
        "approved_contributors", "package_dir", "expected_view_hashes",
        "expected_manifest_sha256", "report_path",
    }
    if for_build:
        allowed.add("source_config")
    unknown = sorted(set(raw) - allowed)
    if unknown:
        raise ValueError(
            f"release spec unknown key(s): {', '.join('spec.' + k for k in unknown)}"
        )
    required = {
        "schema_version", "destination_scope", "categories",
        "approved_contributors", "package_dir",
    }
    if for_build:
        required.add("source_config")
    missing = sorted(k for k in required if k not in raw)
    if missing:
        raise ValueError(
            f"release spec missing key(s): {', '.join('spec.' + k for k in missing)}"
        )

    version = raw.get("schema_version")
    if isinstance(version, bool) or not isinstance(version, int) or version != RELEASE_SPEC_SCHEMA_VERSION:
        raise ValueError("spec.schema_version: must be the exact integer 1")

    # DBF-G4-RELEASE-GATE anchor A (destination-scope refusal)
    if raw.get("destination_scope") != RELEASE_DESTINATION_SCOPE:
        raise ValueError('spec.destination_scope: must be exactly "private-internal"')

    cats = raw.get("categories")
    if (
        not isinstance(cats, list)
        or not cats
        or any(not isinstance(c, str) or not c.strip() for c in cats)
        or len(set(cats)) != len(cats)
    ):
        raise ValueError(
            "spec.categories: must be a non-empty unique list of non-empty strings"
        )

    contribs = raw.get("approved_contributors")
    if not isinstance(contribs, list) or not contribs:
        raise ValueError("spec.approved_contributors: must be a non-empty list")
    approved: List[Dict[str, Any]] = []
    seen_keys = set()
    for idx, item in enumerate(contribs):
        if not isinstance(item, dict) or set(item) != {
            "dataset_id", "category", "revision", "rows"
        }:
            raise ValueError(
                f"spec.approved_contributors[{idx}]: exact keys"
                " {dataset_id, category, revision, rows} required"
            )
        for field in ("dataset_id", "category", "revision"):
            value = item[field]
            if not isinstance(value, str) or not value.strip():
                raise ValueError(
                    f"spec.approved_contributors[{idx}].{field}:"
                    " must be a non-empty string"
                )
        rows = item["rows"]
        if isinstance(rows, bool) or not isinstance(rows, int) or rows < 1:
            raise ValueError(
                f"spec.approved_contributors[{idx}].rows:"
                " must be an exact integer >= 1"
            )
        if item["category"] not in cats:
            raise ValueError(
                f"spec.approved_contributors[{idx}].category:"
                " not in spec.categories"
            )
        key = (item["dataset_id"], item["category"], item["revision"])
        if key in seen_keys:
            raise ValueError(
                f"spec.approved_contributors[{idx}]: duplicate"
                " (dataset_id, category, revision)"
            )
        seen_keys.add(key)
        approved.append(
            {
                "dataset_id": item["dataset_id"],
                "category": item["category"],
                "revision": item["revision"],
                "rows": rows,
            }
        )

    pkg_value = raw.get("package_dir")
    if not isinstance(pkg_value, str) or not pkg_value.strip():
        raise ValueError("spec.package_dir: must be a non-empty string")
    package_dir = Path(pkg_value)

    expected_view_hashes: Dict[str, Dict[str, str]] = {}
    evh = raw.get("expected_view_hashes")
    if evh is not None:
        if not isinstance(evh, dict) or not evh:
            raise ValueError(
                "spec.expected_view_hashes: must be a non-empty mapping"
                " category -> view -> sha256"
            )
        for cat, views in evh.items():
            if cat not in cats:
                raise ValueError(
                    f"spec.expected_view_hashes.{cat}: category not in spec.categories"
                )
            if not isinstance(views, dict) or not views:
                raise ValueError(
                    f"spec.expected_view_hashes.{cat}: must be a non-empty mapping"
                )
            for view, digest in views.items():
                if view not in _RELEASE_VIEW_NAMES:
                    raise ValueError(
                        f"spec.expected_view_hashes.{cat}.{view}:"
                        " view must be train.jsonl or eval.jsonl"
                    )
                if not isinstance(digest, str) or not _RELEASE_HEX64_RE.fullmatch(digest):
                    raise ValueError(
                        f"spec.expected_view_hashes.{cat}.{view}:"
                        " must be a 64-hex lowercase sha256"
                    )
            expected_view_hashes[cat] = dict(views)

    pin = raw.get("expected_manifest_sha256")
    if pin is not None and (
        not isinstance(pin, str) or not _RELEASE_HEX64_RE.fullmatch(pin)
    ):
        raise ValueError(
            "spec.expected_manifest_sha256: must be a 64-hex lowercase sha256"
        )

    report_value = raw.get("report_path")
    if report_value is not None and (
        not isinstance(report_value, str) or not report_value.strip()
    ):
        raise ValueError("spec.report_path: must be a non-empty string")
    report_path = (
        Path(report_value)
        if report_value is not None
        else Path(str(package_dir) + ".release_gate_report.json")
    )
    try:
        report_path.resolve().relative_to(package_dir.resolve())
    except ValueError:
        pass
    else:
        raise ValueError("spec.report_path: must not be inside spec.package_dir")

    source_config: Optional[str] = None
    if for_build:
        sc = raw.get("source_config")
        if not isinstance(sc, str) or not sc.strip():
            raise ValueError(
                "spec.source_config: must be a non-empty string"
                " (required for --release-build)"
            )
        source_config = sc

    return {
        "schema_version": RELEASE_SPEC_SCHEMA_VERSION,
        "destination_scope": raw["destination_scope"],
        "categories": list(cats),
        "approved_contributors": approved,
        "package_dir": package_dir,
        "report_path": report_path,
        "expected_view_hashes": expected_view_hashes,
        "expected_manifest_sha256": pin,
        "source_config": source_config,
    }


def _release_bounded_fault(prefix: str, exc: BaseException) -> ValueError:
    """Collapse a config/YAML fault into the bounded single-line pre-work
    ValueError idiom (first line only, hard length cap)."""
    first = str(exc).strip().splitlines()[0] if str(exc).strip() else type(exc).__name__
    return ValueError(f"{prefix}: {first[:300]}")


def _release_backup_state_db(src_path: Path, dst_path: Path) -> None:
    """DBF-G4 (E3): consistent SQLite backup of the source state DB into
    the package. The sqlite3 backup API produces a byte-consistent copy
    of an open-or-closed database without engaging Python-level state;
    the source is opened READ-ONLY (mode=ro URI) so the build cannot
    modify it; PRAGMA integrity_check must come back ok on the copy or
    the build refuses."""
    if not src_path.exists():
        raise ValueError(f"release-build: source state DB not found: {src_path}")
    try:
        src = sqlite3.connect(src_path.resolve().as_uri() + "?mode=ro", uri=True)
    except sqlite3.Error as exc:
        raise ValueError(
            f"release-build: cannot open source state DB {src_path}"
            f" ({type(exc).__name__})"
        )
    try:
        dst = sqlite3.connect(str(dst_path))
        try:
            src.backup(dst)
            row = dst.execute("PRAGMA integrity_check").fetchone()
        finally:
            dst.close()
    except sqlite3.Error as exc:
        raise ValueError(
            f"release-build: source state DB backup failed ({type(exc).__name__})"
        )
    finally:
        src.close()
    if row is None or str(row[0]).strip().lower() != "ok":
        raise ValueError(
            f"release-build: backup integrity_check not ok for {src_path}"
        )


def _release_build_package(spec: Dict[str, Any], source_cfg: Dict[str, Any]) -> None:
    """DBF-G4 (E3): build the frozen package into a temp staging directory
    under the destination's parent, then rename it into place (no partial
    package on failure; the temp tree is removed). The caller holds the
    source run lock."""
    package_dir = spec["package_dir"]
    src_out = Path(source_cfg["harvester"]["output_dir"])
    src_db = Path(source_cfg["harvester"]["state_db"])
    parent = package_dir.parent
    parent.mkdir(parents=True, exist_ok=True)
    staging_root = Path(tempfile.mkdtemp(prefix=".release-build-", dir=parent))
    try:
        # 1. consistent state-DB backup (source read-only, integrity ok)
        _release_backup_state_db(src_db, staging_root / _RELEASE_DB_NAME)
        pkg_out = staging_root / _RELEASE_OUT_DIR_NAME
        # 2. strict source view scan -> approved-only package views +
        #    byte-exact staging/provenance copies
        contributor_rows: Dict[Tuple[str, str, str], Dict[str, Any]] = {}
        view_row_counts: Dict[Tuple[str, str], int] = {}
        for cat in spec["categories"]:
            approved_keys = {
                (c["dataset_id"], c["revision"])
                for c in spec["approved_contributors"]
                if c["category"] == cat
            }
            cat_dir = pkg_out / cat
            cat_dir.mkdir(parents=True, exist_ok=True)
            for view_name in _RELEASE_VIEW_NAMES:
                records, failures = _scan_gate_view(src_out / cat / view_name)
                if failures:
                    raise ValueError(
                        f"release-build: source view {cat}/{view_name}"
                        f" failed strict scan ({failures[0]['reason']})"
                    )
                kept: List[Dict[str, Any]] = []
                for _line_no, rec in records:
                    key = (str(rec.get("source_dataset")), str(rec.get("sha")).strip())
                    # DBF-G4-RELEASE-GATE anchor F (approved-only view filter)
                    if key in approved_keys:
                        kept.append(rec)
                        info = contributor_rows.setdefault(
                            (cat, key[0], key[1]), {"rows": 0, "views": []}
                        )
                        info["rows"] += 1
                        if view_name not in info["views"]:
                            info["views"].append(view_name)
                _release_write_view(cat_dir / view_name, kept)
                view_row_counts[(cat, view_name)] = len(kept)
            src_cat_dir = src_out / cat
            for ds_id, sha in sorted(approved_keys):
                for side_path in (
                    _corpus_staging_path(src_cat_dir, ds_id, sha),
                    _provenance_path(src_cat_dir, ds_id, sha),
                ):
                    if side_path.exists():
                        dst = cat_dir / "staging" / side_path.name
                        dst.parent.mkdir(parents=True, exist_ok=True)
                        shutil.copy2(side_path, dst)
        # 3. release_config.yaml — the source config with package-absolute
        #    output_dir/state_db, api_key redacted, spec categories only
        pkg_harvester = dict(source_cfg["harvester"])
        pkg_harvester["output_dir"] = (
            package_dir / _RELEASE_OUT_DIR_NAME
        ).resolve().as_posix()
        pkg_harvester["state_db"] = (package_dir / _RELEASE_DB_NAME).resolve().as_posix()
        pkg_llm = dict(pkg_harvester.get("local_llm") or {})
        pkg_llm["api_key"] = ""
        pkg_harvester["local_llm"] = pkg_llm
        pkg_cfg = {
            "harvester": pkg_harvester,
            "categories": {
                cat: dict(source_cfg["categories"][cat]) for cat in spec["categories"]
            },
        }
        validate_config(pkg_cfg)
        _release_atomic_write_text(
            staging_root / _RELEASE_CONFIG_NAME,
            yaml.safe_dump(pkg_cfg, sort_keys=False, default_flow_style=False),
        )
        # 4. release_package_manifest.json — every package file except the
        #    manifest itself, sorted posix relative paths
        views: Dict[str, Dict[str, Any]] = {}
        for cat in spec["categories"]:
            views[cat] = {}
            for view_name in _RELEASE_VIEW_NAMES:
                vpath = pkg_out / cat / view_name
                views[cat][view_name] = {
                    "exists": vpath.exists(),
                    "rows": view_row_counts[(cat, view_name)],
                    "sha256": _file_sha256(vpath) if vpath.exists() else None,
                    "bytes": vpath.stat().st_size if vpath.exists() else 0,
                }
        files = []
        for f in staging_root.rglob("*"):
            if f.is_file():
                rel = f.relative_to(staging_root).as_posix()
                files.append(
                    {
                        "path": rel,
                        "sha256": _file_sha256(f),
                        "bytes": f.stat().st_size,
                    }
                )
        files.sort(key=lambda entry: entry["path"])
        manifest = {
            "schema_version": RELEASE_MANIFEST_SCHEMA_VERSION,
            "created_at": datetime.now(timezone.utc).isoformat(),
            "harvester_version": HARVESTER_VERSION,
            "destination_scope": spec["destination_scope"],
            "categories": list(spec["categories"]),
            "views": views,
            "contributors": [
                {
                    "dataset_id": ds_id,
                    "category": cat,
                    "revision": sha,
                    "rows": info["rows"],
                    "views": sorted(info["views"]),
                }
                for (cat, ds_id, sha), info in sorted(contributor_rows.items())
            ],
            "files": files,
        }
        _release_atomic_write_json(staging_root / _RELEASE_MANIFEST_NAME, manifest)
        # 5. rename into place (package_dir was validated absent-or-empty;
        #    an empty directory has to go for the rename)
        if package_dir.exists():
            try:
                package_dir.rmdir()
            except OSError:
                raise ValueError(
                    f"release-build: package_dir is not empty: {package_dir}"
                )
        os.rename(staging_root, package_dir)
    except BaseException:
        shutil.rmtree(staging_root, ignore_errors=True)
        raise


def _release_gate_verify(
    spec: Dict[str, Any],
    package_dir: Path,
    pkg_cfg: Dict[str, Any],
    manifest: Dict[str, Any],
    state_db: Optional[HarvesterStateDB],
) -> Dict[str, Any]:
    """DBF-G4 (E4): the eight verification checks over the frozen package.
    Read-only — collects issues; never mutates package_dir (the state DB
    handed in is already a temp-file copy). Returns the E5 receipt."""
    issues: List[str] = []
    cats = list(spec["categories"])
    pkg_out = package_dir / _RELEASE_OUT_DIR_NAME
    manifest_path = package_dir / _RELEASE_MANIFEST_NAME

    # ---- check 1: frozen manifest integrity
    manifest_sha = _file_sha256(manifest_path)
    files_missing: List[str] = []
    files_extra: List[str] = []
    hash_mismatches: List[str] = []
    listed: Dict[str, Dict[str, Any]] = {}
    manifest_files = manifest.get("files")
    manifest_shape_ok = (
        isinstance(manifest.get("schema_version"), int)
        and not isinstance(manifest.get("schema_version"), bool)
        and manifest.get("schema_version") == RELEASE_MANIFEST_SCHEMA_VERSION
        and isinstance(manifest.get("created_at"), str)
        and bool(manifest.get("created_at", "").strip())
        and isinstance(manifest.get("harvester_version"), str)
        and bool(manifest.get("harvester_version", "").strip())
        and isinstance(manifest.get("destination_scope"), str)
        and isinstance(manifest.get("categories"), list)
        and all(isinstance(c, str) for c in manifest.get("categories", []))
        and isinstance(manifest.get("views"), dict)
        and isinstance(manifest.get("contributors"), list)
        and isinstance(manifest_files, list)
    )
    if not manifest_shape_ok:
        issues.append("MANIFEST_MISMATCH: manifest shape invalid")
    if isinstance(manifest_files, list):
        for entry in manifest_files:
            if (
                not isinstance(entry, dict)
                or not isinstance(entry.get("path"), str)
                or not entry.get("path")
                or not isinstance(entry.get("sha256"), str)
                or isinstance(entry.get("bytes"), bool)
                or not isinstance(entry.get("bytes"), int)
            ):
                issues.append("MANIFEST_MISMATCH: files entry shape invalid")
                continue
            listed[entry["path"]] = entry
        manifest_rel = manifest_path.relative_to(package_dir).as_posix()
        actual_set = {
            f.relative_to(package_dir).as_posix()
            for f in package_dir.rglob("*")
            if f.is_file()
        }
        for rel, entry in sorted(listed.items()):
            p = package_dir / rel
            if not p.is_file():
                files_missing.append(rel)
                continue
            # DBF-G4-RELEASE-GATE anchor E (manifest sha256 verification)
            if (_file_sha256(p) != entry["sha256"]) or (
                p.stat().st_size != entry["bytes"]
            ):
                hash_mismatches.append(rel)
        for rel in sorted(actual_set - set(listed)):
            if rel != manifest_rel:
                files_extra.append(rel)
    for rel in files_missing:
        issues.append(f"MISSING_FILE: {rel}")
    for rel in files_extra:
        issues.append(f"EXTRA_FILE: {rel}")
    for rel in hash_mismatches:
        issues.append(f"HASH_MISMATCH: {rel}")
    if manifest.get("harvester_version") != HARVESTER_VERSION:
        issues.append(
            "MANIFEST_MISMATCH: harvester_version does not match the running harvester"
        )
    if manifest.get("destination_scope") != RELEASE_DESTINATION_SCOPE:
        issues.append("DESTINATION_SCOPE: manifest destination_scope is not private-internal")
    if list(manifest.get("categories") or []) != cats:
        issues.append("MANIFEST_MISMATCH: manifest categories do not match the spec")
    manifest_verified = (
        manifest_shape_ok and not files_missing and not files_extra and not hash_mismatches
    )
    pin = spec.get("expected_manifest_sha256")
    if pin is not None and pin != manifest_sha:
        issues.append("EXPECTED_MANIFEST_MISMATCH: manifest sha256 does not match the spec pin")

    # ---- check 2: package config sanity (paths inside the package,
    # matching the frozen layout; api_key empty is expected, never checked)
    harvester_cfg = pkg_cfg["harvester"]
    config_paths_ok = (
        Path(harvester_cfg["state_db"]).resolve()
        == (package_dir / _RELEASE_DB_NAME).resolve()
        and Path(harvester_cfg["output_dir"]).resolve() == pkg_out.resolve()
    )
    if not config_paths_ok:
        issues.append(
            "CONFIG_PATH_MISMATCH: release_config state_db/output_dir do not"
            " match the package layout"
        )

    # ---- checks 3/5/6 inputs: strict view scan + recomputed view facts
    recomputed_views: Dict[str, Dict[str, Any]] = {}
    view_records: Dict[Tuple[str, str], List[Tuple[int, Dict[str, Any]]]] = {}
    manifest_views = manifest.get("views") if isinstance(manifest.get("views"), dict) else {}
    actual_contributors: Dict[Tuple[str, str, str], Dict[str, Any]] = {}
    for cat in cats:
        recomputed_views[cat] = {}
        cat_dir = pkg_out / cat
        for view_name in _RELEASE_VIEW_NAMES:
            vpath = cat_dir / view_name
            records, failures = _scan_gate_view(vpath)
            view_records[(cat, view_name)] = records
            entry = {
                "exists": vpath.exists(),
                "rows": len(records),
                "sha256": _file_sha256(vpath) if vpath.exists() else None,
                "bytes": vpath.stat().st_size if vpath.exists() else 0,
            }
            recomputed_views[cat][view_name] = entry
            for failure in failures:
                issues.append(
                    f"VIEW_FAILURE: {cat}/{view_name} {failure['reason']}"
                )
            cat_views = manifest_views.get(cat)
            if not isinstance(cat_views, dict) or cat_views.get(view_name) != entry:
                issues.append(
                    f"VIEW_HASH_MISMATCH: {cat}/{view_name} does not match the manifest"
                )
            expected = spec["expected_view_hashes"].get(cat, {}).get(view_name)
            if expected is not None and expected != entry["sha256"]:
                issues.append(
                    f"EXPECTED_VIEW_HASH_MISMATCH: {cat}/{view_name}"
                    " does not match the spec pin"
                )
            for _line_no, rec in records:
                info = actual_contributors.setdefault(
                    (cat, str(rec.get("source_dataset")), str(rec.get("sha")).strip()),
                    {"rows": 0, "views": []},
                )
                info["rows"] += 1
                if view_name not in info["views"]:
                    info["views"].append(view_name)
    actual_contributor_list = [
        {
            "dataset_id": ds_id,
            "category": cat,
            "revision": sha,
            "rows": info["rows"],
            "views": sorted(info["views"]),
        }
        for (cat, ds_id, sha), info in sorted(actual_contributors.items())
    ]
    manifest_contributors = manifest.get("contributors")
    if manifest_contributors != actual_contributor_list:
        issues.append(
            "MANIFEST_MISMATCH: manifest contributors do not match the package views"
        )

    # ---- check 4: export gate exit-0 semantics on the package
    allowlist = _license_allowlist_from_config(harvester_cfg.get("license_allowlist"))
    if state_db is not None:
        gate_report, all_resolved = build_export_gate_report(
            pkg_out, state_db, cats, allowlist
        )
        gate_contributors = [
            {
                "dataset_id": e["dataset_id"],
                "category": e["category"],
                "revision": e["revision"],
                "rows": e["rows"],
                "views": list(e.get("views", [])),
                "verdict": e.get("verdict"),
                "reason": e.get("reason"),
            }
            for cat in cats
            for e in gate_report["categories"][cat]["contributors"]
        ]
        if gate_report["view_failures_total"]:
            for cat in cats:
                for failure in gate_report["categories"][cat]["view_failures"]:
                    issues.append(
                        f"VIEW_FAILURE: {cat}/{failure['view']} {failure['reason']}"
                    )
        if gate_report["contributors_total"] < 1:
            issues.append("EXPORT_GATE_BLOCKED: contributors_total < 1")
        if gate_report["contributors_blocked"] > 0 or not all_resolved:
            for c in gate_contributors:
                if c["verdict"] != "ALLOWED":
                    issues.append(
                        f"EXPORT_GATE_BLOCKED: {c['category']}/{c['dataset_id']}"
                        f"@{c['revision']} {c['verdict']}/{c['reason']}"
                    )
        export_gate_summary = {
            "contributors_total": gate_report["contributors_total"],
            "contributors_blocked": gate_report["contributors_blocked"],
            "view_failures_total": gate_report["view_failures_total"],
            "rows_considered": gate_report["rows_considered"],
            "contributors": gate_contributors,
        }
    else:
        gate_contributors = []
        issues.append(
            "STATE_DB_UNREADABLE: package harvester_state.db cannot be opened"
        )
        export_gate_summary = {
            "contributors_total": 0,
            "contributors_blocked": 0,
            "view_failures_total": 0,
            "rows_considered": 0,
            "contributors": [],
        }

    # ---- check 5: nonempty counts (both views of every in-scope category)
    for cat in cats:
        for view_name in _RELEASE_VIEW_NAMES:
            entry = recomputed_views[cat][view_name]
            # DBF-G4-RELEASE-GATE anchor B (nonempty-view enforcement)
            if not entry["exists"] or entry["rows"] <= 0:
                issues.append(f"EMPTY_VIEW: {cat}/{view_name} has no rows")

    # ---- check 6: exact approved-ledger reconciliation
    actual_map = {
        (c["dataset_id"], c["category"], c["revision"]): c["rows"]
        for c in gate_contributors
    }
    approved_map = {
        (c["dataset_id"], c["category"], c["revision"]): c["rows"]
        for c in spec["approved_contributors"]
    }
    # DBF-G4-RELEASE-GATE anchor D (approved-ledger reconciliation)
    missing = sorted(k for k in approved_map if k not in actual_map)
    extra = sorted(k for k in actual_map if k not in approved_map)
    row_mismatches = [
        {
            "dataset_id": k[0],
            "category": k[1],
            "revision": k[2],
            "approved_rows": approved_map[k],
            "actual_rows": actual_map[k],
        }
        for k in sorted(set(approved_map) & set(actual_map))
        if approved_map[k] != actual_map[k]
    ]
    for k in missing:
        issues.append(f"MISSING_CONTRIBUTOR: {k[1]}/{k[0]}@{k[2]}")
    for k in extra:
        issues.append(f"EXTRA_CONTRIBUTOR: {k[1]}/{k[0]}@{k[2]}")
    for m in row_mismatches:
        issues.append(
            f"ROW_MISMATCH: {m['category']}/{m['dataset_id']}@{m['revision']}"
            f" approved {m['approved_rows']} row(s), actual {m['actual_rows']}"
        )

    # ---- check 7: split integrity across the exact package
    train_hashes = set()
    eval_hashes = set()
    orphan_rows = 0
    ownership_mismatches = 0
    for cat in cats:
        for view_name in _RELEASE_VIEW_NAMES:
            split = "train" if view_name == "train.jsonl" else "eval"
            target = train_hashes if split == "train" else eval_hashes
            for _line_no, rec in view_records[(cat, view_name)]:
                content_sha = _record_content_sha(rec)
                if content_sha is None:
                    orphan_rows += 1
                    continue
                target.add(content_sha)
                if state_db is None:
                    ownership_mismatches += 1
                    continue
                claim = state_db.lookup_content(content_sha)
                if claim is None or claim.get("split") != split:
                    ownership_mismatches += 1
    overlap = train_hashes & eval_hashes
    # DBF-G4-RELEASE-GATE anchor C (train/eval split-leak enforcement)
    if overlap:
        issues.append(
            f"SPLIT_LEAK: {len(overlap)} content hash(es) appear in both"
            " train and eval views"
        )
    if orphan_rows:
        issues.append(
            f"SPLIT_OWNERSHIP: {orphan_rows} row(s) without a computable content hash"
        )
    if ownership_mismatches:
        issues.append(
            f"SPLIT_OWNERSHIP: {ownership_mismatches} row(s) whose content_index"
            " split does not match the view"
        )

    # ---- check 8: destination scope (spec is validated private-internal;
    # the re-check is defense in depth, the manifest check is the real one)
    if spec.get("destination_scope") != RELEASE_DESTINATION_SCOPE:
        issues.append("DESTINATION_SCOPE: spec destination_scope is not private-internal")
    if manifest.get("destination_scope") != RELEASE_DESTINATION_SCOPE:
        issues.append("DESTINATION_SCOPE: manifest destination_scope is not private-internal")

    issues = sorted(set(issues))
    status = "passed" if not issues else "blocked"
    return {
        "schema_version": RELEASE_SPEC_SCHEMA_VERSION,
        "mode": RELEASE_GATE_MODE,
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "harvester_version": HARVESTER_VERSION,
        "package_dir": str(package_dir),
        "destination_scope": spec["destination_scope"],
        "status": status,
        "exit_code": 0 if status == "passed" else RUN_EXIT_EXPORT_BLOCKED,
        "categories": cats,
        "approved_contributors": len(spec["approved_contributors"]),
        "views": recomputed_views,
        "manifest": {
            "sha256": manifest_sha,
            "verified": manifest_verified,
            "files_checked": len(listed),
            "files_missing": files_missing,
            "files_extra": files_extra,
            "hash_mismatches": hash_mismatches,
        },
        "reconciliation": {
            "actual_contributors": len(actual_map),
            "approved_contributors": len(approved_map),
            "missing_contributors": [
                {"dataset_id": k[0], "category": k[1], "revision": k[2]}
                for k in missing
            ],
            "extra_contributors": [
                {"dataset_id": k[0], "category": k[1], "revision": k[2]}
                for k in extra
            ],
            "row_mismatches": row_mismatches,
        },
        "export_gate": export_gate_summary,
        "split_integrity": {
            "ok": not overlap and not orphan_rows and not ownership_mismatches,
            "train_hashes": len(train_hashes),
            "eval_hashes": len(eval_hashes),
            "orphan_rows": orphan_rows,
            "overlap": len(overlap),
            "ownership_mismatches": ownership_mismatches,
        },
        "issues": issues,
    }


def _release_gate_check(spec: Dict[str, Any]) -> int:
    """DBF-G4 (E4/E5): run the read-only release gate over the frozen
    package named in the (already validated) spec. Precondition faults
    (missing package/config/manifest, invalid config or manifest JSON)
    raise a bounded single-line ValueError with NOTHING written; every
    verification failure is collected into the blocked receipt (atomic
    write to spec.report_path, outside the package) and the run returns
    RUN_EXIT_EXPORT_BLOCKED (3). The package state DB is copied to a
    temp file before HarvesterStateDB opens it — package_dir is never
    mutated, no lock is taken, nothing is written inside it."""
    package_dir = spec["package_dir"]
    if not package_dir.is_dir():
        raise ValueError(f"release-gate: package_dir not found: {package_dir}")
    config_path = package_dir / _RELEASE_CONFIG_NAME
    if not config_path.is_file():
        raise ValueError(f"release-gate: release_config.yaml missing in {package_dir}")
    try:
        pkg_cfg = validate_config(yaml.safe_load(config_path.read_text(encoding="utf-8")))
    except ConfigError as exc:
        raise _release_bounded_fault("release-gate: release_config.yaml invalid", exc)
    except yaml.YAMLError as exc:
        raise _release_bounded_fault("release-gate: release_config.yaml invalid YAML", exc)
    except (OSError, UnicodeDecodeError) as exc:
        raise ValueError(
            f"release-gate: release_config.yaml unreadable ({type(exc).__name__})"
        )
    manifest_path = package_dir / _RELEASE_MANIFEST_NAME
    if not manifest_path.is_file():
        raise ValueError(
            f"release-gate: release_package_manifest.json missing in {package_dir}"
        )
    try:
        manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    except (OSError, UnicodeDecodeError, json.JSONDecodeError) as exc:
        raise ValueError(
            f"release-gate: release_package_manifest.json invalid JSON"
            f" ({type(exc).__name__})"
        )
    if not isinstance(manifest, dict):
        raise ValueError("release-gate: release_package_manifest.json must be a JSON object")
    db_path = package_dir / _RELEASE_DB_NAME
    if not db_path.is_file():
        raise ValueError(f"release-gate: harvester_state.db missing in {package_dir}")
    with tempfile.TemporaryDirectory(prefix="release-gate-") as tmp_dir:
        db_copy = Path(tmp_dir) / _RELEASE_DB_NAME
        shutil.copy2(db_path, db_copy)
        state_db: Optional[HarvesterStateDB] = None
        try:
            state_db = HarvesterStateDB(str(db_copy))
            receipt = _release_gate_verify(spec, package_dir, pkg_cfg, manifest, state_db)
        except sqlite3.Error:
            receipt = _release_gate_verify(spec, package_dir, pkg_cfg, manifest, None)
        finally:
            if state_db is not None:
                state_db.close()
    exit_code = receipt["exit_code"]
    _release_atomic_write_json(spec["report_path"], receipt)
    LOG.info(
        f"Release gate: {receipt['status']} (exit {exit_code}),"
        f" {len(receipt['issues'])} issue(s) -> {spec['report_path']}"
    )
    for issue in receipt["issues"]:
        LOG.warning(f"RELEASE-GATE-ISSUE: {issue}")
    return exit_code


def _run_release_build(spec_path: str) -> int:
    """--release-build: build the frozen release subset package from the
    source candidate named in the spec, then run the release gate on the
    built package and return its exit code (0 passed / 3 blocked; 2 when
    the source run lock is held — nothing built). The whole read phase
    holds the source run lock (mode "release-build"); malformed source
    views/config/DB are bounded pre-work-style ValueErrors with nothing
    created."""
    if yaml is None:
        raise RuntimeError(
            "`PyYAML` package is required to read the source configuration"
            " file; install it with `pip install PyYAML` (see requirements.txt)."
        )
    _configure_console_logging()
    spec = _load_release_spec(spec_path, for_build=True)
    package_dir = spec["package_dir"]
    if package_dir.exists():
        if not (package_dir.is_dir() and not any(package_dir.iterdir())):
            raise ValueError(
                f"release-build: package_dir exists and is not empty: {package_dir}"
            )
    source_cfg_path = Path(spec["source_config"])
    try:
        source_cfg = validate_config(
            yaml.safe_load(source_cfg_path.read_text(encoding="utf-8"))
        )
    except FileNotFoundError:
        raise ValueError(f"release-build: source config not found: {spec['source_config']}")
    except ConfigError as exc:
        raise _release_bounded_fault("release-build: source config invalid", exc)
    except yaml.YAMLError as exc:
        raise _release_bounded_fault("release-build: source config invalid YAML", exc)
    except (OSError, UnicodeDecodeError) as exc:
        raise ValueError(
            f"release-build: source config unreadable ({type(exc).__name__})"
        )
    unknown_cats = [c for c in spec["categories"] if c not in source_cfg["categories"]]
    if unknown_cats:
        raise ValueError(
            "release-build: spec category(ies) absent from the source config:"
            f" {', '.join(unknown_cats)}"
        )
    lock_path = _run_lock_path(source_cfg["harvester"])
    if not _acquire_run_lock(lock_path, "release-build"):
        return RUN_EXIT_LOCKED
    try:
        _release_build_package(spec, source_cfg)
    finally:
        _release_run_lock(lock_path)
    return _release_gate_check(spec)


def _run_release_gate(spec_path: str) -> int:
    """--release-gate: read-only verification of an existing frozen
    release package against the approved ledger (E4). Never mutates
    package_dir; writes only the receipt, outside the package."""
    if yaml is None:
        raise RuntimeError(
            "`PyYAML` package is required to read the package configuration"
            " file; install it with `pip install PyYAML` (see requirements.txt)."
        )
    _configure_console_logging()
    spec = _load_release_spec(spec_path, for_build=False)
    return _release_gate_check(spec)


def run(argv: Optional[List[str]] = None) -> int:
    """
    R-9-hardened entry point (the pre-R-9 main() body), extended by the
    R-6 revision mode and the R-16 operator surface. Returns a
    process-style exit code: 0 when every attempted category completed,
    1 when at least one category failed (the manifest and the log
    record which — a partial run is no longer a silent success), and
    RUN_EXIT_LOCKED (2) when another run holds the lockfile and this
    instance did no work at all.

    Hardening order matters: the PyYAML guard fires before any work;
    the huggingface_hub guard fires before any HARVEST work (the
    --revise path is offline corpus maintenance and deliberately does
    not require the Hub client); the config is schema-validated
    (ConfigError names the exact key paths); --category is resolved
    against the config BEFORE any state-DB or network work (no DB file
    is created, no Hub client is constructed for an unknown category).
    The R-11 config wiring — per-category `verifier` values selecting
    freshness strategies — happens after validation and category
    resolution, before either mode's loop (harvest AND --revise
    re-audit through check_freshness).

    --revise (R-6): drains the quarantine work queue instead of
    harvesting — per --category or all categories, writing the same
    atomic incremental manifest (run header mode="revise", per-category
    revise summaries with the drained counters, per-dataset entries
    reflecting reintegration re-recordings).

    R-14 (Opt-5): --workers / --timeout configure the parallel phases.
    --workers N runs the three discovery rank sources, the per-dataset
    preview streams, and the (cache-miss) Gemma schema-map calls on a
    bounded ThreadPoolExecutor of N threads; --workers 1 (the default)
    executes the same phased pipeline INLINE on the coordinator thread —
    the exactly-serial baseline. Per-category harvesting, staging
    writes, compaction, and the state DB stay on the coordinator thread
    at every worker count (the L-8/R-6 scope ruling: no interleaving of
    staging writers is possible intra-process; the multi-PROCESS guard
    is the R-16 lockfile below). --timeout is the per-call timeout in
    seconds for every Gemma chat-completion HTTP call (the repair retry
    gets its own equal budget); a timed-out call records a transient
    GEMMA_ERROR and the R-5 backoff applies. Both settings are recorded
    in the harvest manifest's run header.

    R-16 (L-8): the whole run (harvest, revise, and every mutating
    recovery action) runs under the run lockfile — see the lockfile
    block above run(). R-16 recovery flags: --recover DATASET re-
    qualifies dead-letter/blocked rows, --clear-schema-cache deletes
    cached verdicts (optionally scoped by --dataset), --no-schema-cache
    bypasses cache reads for one harvest run, --list-deadletters is
    the read-only inventory, --unlock removes a (stale or otherwise)
    lock and exits. SRC-RETIRE-1 adds the export-exclusion lever:
    --retire-source DATASET --retire-note RATIONALE --retired-by
    IDENTITY strips the dataset's rows from the category's exported
    train/eval views, records the retired_sources ledger row, and exits
    (see _run_retire_source). DEFER-UNVERIFIED-1 adds the recoverable
    counterpart: --defer-source DATASET --defer-note RATIONALE
    --deferred-by IDENTITY [--duplicate-report PATH] moves the view rows
    into a preserved deferred/ archive with a provenance sidecar, records
    the pending-verification deferred_sources ledger row (schema v10) and
    exits (see _run_defer_source). TOMB-1 adds the request tombstone
    levers (CA CONTRACT §9a): --open-request REQUEST_ID records the
    tombstone (idempotent, re-open preserves opened_at), --clear-request
    REQUEST_ID deletes it (absent id = no-op), --list-requests is the
    read-only inventory — ids validated against the CA request-id pattern
    before any DB work; the write levers are lock-guarded like --recover,
    the list works under a held lock.

    LEVER-GUARD-1 (TOMB-1 auditor finding 2): the "combine with nothing
    else" contract is now ENFORCED in the pre-work window. run() takes
    exactly ONE action lever (--revise, --recover, --clear-schema-cache,
    --list-deadletters, --open-request, --clear-request, --list-requests,
    --unlock, --export-check, --decide-license, --decide-split-role,
    --retire-source, --defer-source, the BARE --duplicate-report
    audit — with a PATH the flag is a --defer-source input, not an
    action — and the DBF-G4 release levers --release-build/--release-gate,
    which dispatch immediately after the guard, BEFORE the --config
    read, because the release spec is self-contained); two or more
    refuse, instead of one being silently dropped
    or the recovery block silently co-firing them. The harvest-mode
    knobs (--workers/--timeout/--no-schema-cache/--kaggle-config/
    --discovery-config) refuse with any action lever, and a scoping/
    input modifier refuses unless the chosen action consumes it (see
    _lever_guard for the full consumption map). Every refusal is a
    bounded single-line ValueError BEFORE the config read, before any
    lock, before any DB file — nothing is executed; --list-requests
    stays lock-free, the guard only refuses conflicting companions.
    """
    parser = argparse.ArgumentParser(description="Run Gemma-driven HuggingFace dataset harvester for NCM.")
    parser.add_argument("--config", type=str, default="categories.yaml", help="Path to categories.yaml")
    parser.add_argument("--category", type=str, default=None, help="Run a single category (default: all)")
    parser.add_argument(
        "--revise",
        action="store_true",
        help="Revision stage: drain the quarantine work queue (deterministic codemods"
        " + re-audit + reintegration) instead of harvesting; offline, no LLM/Hub calls",
    )
    parser.add_argument(
        "--workers",
        action=_SuppliedFlagAction,
        type=int,
        default=DEFAULT_HARVEST_WORKERS,
        help="R-14: max worker threads for the parallel phases (discovery rank"
        " sources, dataset preview streams, Gemma schema-map calls). 1 = exactly"
        " the serial baseline (default: %(default)s). Harvesting/staging/"
        "compaction stay sequential on the coordinator thread regardless of"
        " this value. Harvest mode only: the pre-work lever guard refuses it"
        " with any action lever.",
    )
    parser.add_argument(
        "--timeout",
        action=_SuppliedFlagAction,
        type=float,
        default=GEMMA_TIMEOUT_SECONDS,
        help="R-14: per-call timeout in seconds for every Gemma chat-completion"
        " HTTP call; the repair retry gets its own equal budget"
        " (default: %(default)s). Harvest mode only: the pre-work lever guard"
        " refuses it with any action lever.",
    )
    parser.add_argument(
        "--recover",
        type=str,
        default=None,
        metavar="DATASET_ID",
        help="R-16 operator recovery: delete the dataset's state rows so the next"
        " harvest re-attempts it (re-qualifies YIELD_EXHAUSTED / ERROR_EXHAUSTED"
        " / EMPTY_DATASET / LICENSE_BLOCKED rows; idempotent, never deletes"
        " staging). Scope with --category (default: all categories). Exits"
        " after the deletion; combine with nothing else (the pre-work lever"
        " guard enforces this: conflicting flags refuse loudly before any"
        " work).",
    )
    parser.add_argument(
        "--clear-schema-cache",
        action="store_true",
        help="R-16 operator recovery (R-13 lever): delete cached schema-map"
        " verdicts - the only way to force a re-judge of a sticky cached"
        " verdict, rejections included. Scope with --category and/or --dataset"
        " (default: every category). Exits after the deletion.",
    )
    parser.add_argument(
        "--no-schema-cache",
        action="store_true",
        help="R-16: bypass schema-map cache READS for this harvest run (every"
        " verdict is a fresh LLM consultation; fresh verdicts are still"
        " STORED, healing any poisoned row). Harvest mode only; --revise"
        " never consults the cache.",
    )
    parser.add_argument(
        "--list-deadletters",
        action="store_true",
        help="R-16 read-only inventory: list dead-letter/blocked rows"
        " (YIELD_EXHAUSTED / ERROR_EXHAUSTED / EMPTY_DATASET /"
        " LICENSE_BLOCKED) with their recovery levers. Exits without"
        " harvesting.",
    )
    parser.add_argument(
        "--dataset",
        type=str,
        default=None,
        metavar="DATASET_ID",
        help="Optional dataset scope for --clear-schema-cache.",
    )
    parser.add_argument(
        "--open-request",
        type=str,
        default=None,
        metavar="REQUEST_ID",
        help="TOMB-1 request tombstone (CA CONTRACT §9a): record REQUEST_ID"
        " as received-and-open. The tombstone is two columns (id + opened_at"
        " UTC) and NOTHING else - the ask, protocol, verdict and outcome"
        " live in the Corpus Architect. Idempotent: re-opening an already"
        " open id preserves the original opened_at. REQUEST_ID must match"
        " ^REQ-[0-9]{4}-[0-9]{2}-[0-9]{2}-[0-9]{3}$ (malformed ids are"
        " rejected before any DB work). Lock-guarded (mode recovery), like"
        " --recover. Exits after the record; combine with nothing else (the"
        " pre-work lever guard enforces this: conflicting flags refuse"
        " loudly before any work).",
    )
    parser.add_argument(
        "--clear-request",
        type=str,
        default=None,
        metavar="REQUEST_ID",
        help="TOMB-1 request tombstone: delete the tombstone for REQUEST_ID"
        " once the Corpus Architect has cleared the work (the harvester"
        " then forgets the request entirely). Absent id = 0-row no-op, exit"
        " 0 (idempotent). Never touches dataset state rows, staging, the"
        " ledgers or the views. Same id pattern and lock discipline as"
        " --open-request. Exits after the deletion; combine with nothing"
        " else (the pre-work lever guard enforces this: conflicting flags"
        " refuse loudly before any work).",
    )
    parser.add_argument(
        "--list-requests",
        action="store_true",
        help="TOMB-1 read-only inventory: list the open request tombstones"
        " (ids sorted, with opened_at) or the clear empty message. Read-"
        " only: works while another run holds the lock. Exits without"
        " harvesting.",
    )
    parser.add_argument(
        "--unlock",
        action="store_true",
        help="R-16: remove the run lockfile and exit (operator recovery after a"
        " crashed run left it behind - force-clears even a live lock, the"
        " operator's call).",
    )
    parser.add_argument(
        "--export-check",
        action="store_true",
        help="P0-3: run the STRICT EXPORT GATE against the materialized"
        " train/eval views - every contributor (dataset, revision) must"
        " resolve to a policy decision (explicit via --decide-license, or a"
        " clean single allowlist match). Writes"
        " export_gate_report.json; exits RUN_EXIT_EXPORT_BLOCKED (3) when"
        " anything is blocked or requires review.",
    )
    parser.add_argument(
        "--release-build",
        type=str,
        default=None,
        metavar="SPEC_JSON",
        help="DBF-G4-RELEASE-GATE: build a frozen release subset package"
        " from the source candidate named in SPEC_JSON (strict release"
        " spec: schema_version 1, destination_scope private-internal,"
        " categories + approved_contributors with exact rows). Copies a"
        " consistent SQLite backup of the source state DB, writes ONLY"
        " the approved contributors' view rows plus byte-exact"
        " staging/provenance sidecars, a redacted release_config.yaml"
        " (api_key empty) and release_package_manifest.json into"
        " spec.package_dir (must not exist or be empty), then runs the"
        " release gate on the built package and writes the receipt"
        " (default <package_dir>.release_gate_report.json). Exits 0 gate"
        " passed / 3 blocked / 2 source run lock held. Standalone action"
        " lever: combine with nothing else (the pre-work lever guard"
        " enforces it); no --config is read - the spec is"
        " self-contained.",
    )
    parser.add_argument(
        "--release-gate",
        type=str,
        default=None,
        metavar="SPEC_JSON",
        help="DBF-G4-RELEASE-GATE: read-only verification of an existing"
        " frozen release package against the approved ledger in"
        " SPEC_JSON: frozen manifest integrity (sha256/bytes/exact file"
        " set), package config sanity, recomputed view hashes, the"
        " strict export gate with exit-0 semantics (every contributor"
        " ALLOWED, zero view failures), nonempty train/eval counts per"
        " category, exact approved-ledger reconciliation and"
        " cross-package train/eval split integrity (content_index"
        " ownership, no leak), destination scope private-internal."
        " Writes the release receipt (never inside the package); exits 0"
        " passed / 3 blocked. Never mutates package_dir. Standalone"
        " action lever: combine with nothing else; no --config is read.",
    )
    parser.add_argument(
        "--duplicate-report",
        nargs="?",
        const=True,
        default=None,
        metavar="PATH",
        help="DUP-CHECK-1 read-only duplicate audit: classify duplicated"
        " content (exact_record / target / header / near) across the"
        " materialized train/eval views — within and across sources and"
        " categories. Writes duplicate_report.json (atomic; deterministic,"
        " no wall-clock fields; the near class uses MinHash/LSH over"
        " full_code token shingles at --duplicate-threshold). Scope with"
        " --category (default: every category). Offline: no harvest, no"
        " network/LLM, no state-DB open or write; lock-guarded (mode"
        " duplicate-report). Exits after writing the report; combine with"
        " nothing else (the pre-work lever guard enforces this: conflicting"
        " flags refuse loudly before any work). DEFER-UNVERIFIED-1 second"
        " shape: WITH --defer-source"
        " it instead takes the PATH of an existing DUP-CHECK-1 report whose"
        " sources[DATASET_ID] block is stored as the deferral's"
        " duplicate_profile (an invalid report or a missing source block"
        " fails loudly, before anything moves); the bare flag form is the"
        " audit, a PATH alone without --defer-source is refused.",
    )
    parser.add_argument(
        "--duplicate-threshold",
        action=_SuppliedFlagAction,
        type=float,
        default=DUP_THRESHOLD_DEFAULT,
        help="DUP-CHECK-1: Jaccard threshold for the near class of"
        " --duplicate-report, 0 < t <= 1 (default: %(default)s). Consumed"
        " by the bare audit only (the pre-work lever guard refuses it"
        " elsewhere).",
    )
    parser.add_argument(
        "--decide-license",
        type=str,
        default=None,
        metavar="DATASET",
        help="P0-3: record the reviewed license decision for DATASET (with"
        " --decision allow|block, optional --decision-sha / --decision-note"
        " / --decided-by), resolving it in the next --export-check.",
    )
    parser.add_argument(
        "--decision",
        type=str,
        choices=["allow", "block"],
        default=None,
        help="The decision value for --decide-license / --decide-split-role.",
    )
    parser.add_argument(
        "--decision-sha",
        type=str,
        default=None,
        help="Optional revision (staging sha-key) to scope the --decide-license"
        " decision to; defaults to the dataset's current state-DB revision.",
    )
    parser.add_argument(
        "--decision-note",
        type=str,
        default=None,
        help="Optional evidence note stored with the --decide-license decision.",
    )
    parser.add_argument(
        "--decided-by",
        type=str,
        default=None,
        help="Optional reviewer identity stored with the --decide-license decision.",
    )
    parser.add_argument(
        "--decide-split-role",
        type=str,
        default=None,
        metavar="DATASET",
        help="P0/P1 iter-2 (audit F3): record the reviewed training-eligibility"
        " decision for one source split (with --decision-split NAME and"
        " --decision allow|block; optional --decision-note / --decided-by),"
        " resolving an unknown-role contributor (e.g. filedata) in the next"
        " --export-check. Separate ledger from --decide-license; held-out"
        " splits are not decidable.",
    )
    parser.add_argument(
        "--decision-split",
        type=str,
        default=None,
        help="The source split name for --decide-split-role.",
    )
    parser.add_argument(
        "--retire-source",
        type=str,
        default=None,
        metavar="DATASET_ID",
        help="SRC-RETIRE-1 operator exclusion: remove every (DATASET_ID,"
        " category) row from the category's exported train/eval VIEWS (atomic"
        " rewrite; every surviving line stays byte-for-byte verbatim, term-"
        " inators included) and record the retirement in the retired_sources"
        " ledger with --retire-note RATIONALE and --retired-by IDENTITY (both"
        " required). Staging files, provenance sidecars and the quarantine"
        " view are NOT touched (preserve-staging discipline, like --recover);"
        " the next --export-check no longer counts the dataset as a"
        " contributor and surfaces the retirement with its rationale. Scope"
        " with --category (default: every category; one ledger row per"
        " category actually holding the dataset). Offline, idempotent (re-"
        " retiring an already-retired dataset is a 0-row no-op that leaves"
        " the ledger untouched), lock-guarded. Exits after the retirement;"
        " combine with nothing else (the pre-work lever guard enforces"
        " this: conflicting flags refuse loudly before any work).",
    )
    parser.add_argument(
        "--retire-note",
        type=str,
        default=None,
        metavar="RATIONALE",
        help="SRC-RETIRE-1: non-blank exclusion rationale stored with the"
        " --retire-source ledger row and surfaced in the export-gate report.",
    )
    parser.add_argument(
        "--retired-by",
        type=str,
        default=None,
        metavar="IDENTITY",
        help="SRC-RETIRE-1: non-blank operator identity recorded on the"
        " --retire-source ledger row.",
    )
    parser.add_argument(
        "--defer-source",
        type=str,
        default=None,
        metavar="DATASET_ID",
        help="DEFER-UNVERIFIED-1 recoverable deferral: move every (DATASET_ID,"
        " category) row out of the category's exported train/eval VIEWS into a"
        " preserved archive <output_dir>/<category>/deferred/<slug>@<sha>__<sta"
        "mp>.jsonl (surviving view lines stay byte-for-byte verbatim, termina-"
        " tors included; train then eval, file order; a fully-deferred view is"
        " emptied, never deleted) and record a pending-verification entry in the"
        " deferred_sources ledger with --defer-note RATIONALE and --deferred-by"
        " IDENTITY (both required) plus a <archive>.provenance.json sidecar"
        " (per-view counts, removed view/line map, archive sha256/bytes, dupli-"
        " cate profile, identity, note, UTC, status, deferral_history). Optional"
        " --duplicate-report PATH attaches the DUP-CHECK-1 sources[DATASET_ID]"
        " block as the duplicate evidence (null when absent — never invented)."
        " Staging files, provenance sidecars, quarantine, revised and the state"
        " rows are NOT touched (preserve-staging discipline, like --recover)."
        " The next --export-check no longer counts the dataset as a contributor"
        " and surfaces the deferral in the deferred_sources section. Scope with"
        " --category (default: every category; one ledger row per category"
        " actually holding the dataset). Offline, idempotent (re-deferring an"
        " already-deferred dataset is a 0-row no-op; re-materialized rows yield"
        " a NEW archive, the old one stays), lock-guarded (mode defer-source)."
        " Exits after the deferral; combine with nothing else (the pre-work"
        " lever guard enforces this: conflicting flags refuse loudly before"
        " any work).",
    )
    parser.add_argument(
        "--defer-note",
        type=str,
        default=None,
        metavar="RATIONALE",
        help="DEFER-UNVERIFIED-1: non-blank deferral rationale stored with the"
        " --defer-source ledger row and provenance sidecar and surfaced in the"
        " export-gate report.",
    )
    parser.add_argument(
        "--deferred-by",
        type=str,
        default=None,
        metavar="IDENTITY",
        help="DEFER-UNVERIFIED-1: non-blank operator identity recorded on the"
        " --defer-source ledger row.",
    )
    parser.add_argument(
        "--kaggle-config",
        type=str,
        default=None,
        metavar="PATH",
        help="KAGGLE-2: path to a pinned-Kaggle config file (YAML) mapping"
        " category name -> list of pinned entries {dataset, version, file,"
        " license?}; a category listed there is harvested through the pinned"
        " Kaggle source (exact version+file reads, NO catalog search) while"
        " every other category keeps the Hugging Face default. A separate"
        " file by design: the R-11 shipped-yaml key surface is frozen (the"
        " same zero-yaml-surface decision as --workers/--timeout). Requires"
        " the optional kagglehub dependency at download time; harvest mode"
        " only.",
    )
    parser.add_argument(
        "--discovery-config",
        type=str,
        default=None,
        metavar="PATH",
        help="HANDOFF-1: path to an optional discovery-filter config file"
        " (YAML) mapping category name -> filter rule {modals, tasks,"
        " min_size, exclude_variants}; a category listed there has its"
        " discovery candidates filtered BEFORE the harvest pre-check"
        " (dropped candidates are counted in the category summary's"
        " discovery_filtered counter; missing metadata is kept — unknown"
        " is not bad). Every category absent from the file keeps the"
        " unfiltered default. A separate file by design: the R-11"
        " shipped-yaml key surface is frozen (the same zero-yaml-surface"
        " decision as --kaggle-config). Harvest mode only.",
    )
    args = parser.parse_args(argv)

    # R-14: loud flag validation before any work — the same pre-work
    # contract as the unknown --category check below (a garbage flag fails
    # before a DB file is created or a network client is constructed).
    if args.workers < 1:
        raise ValueError(f"--workers must be an integer >= 1, got {args.workers}")
    if not (args.timeout > 0):
        raise ValueError(f"--timeout must be a positive number of seconds, got {args.timeout}")
    if args.duplicate_report and not (0.0 < args.duplicate_threshold <= 1.0):
        raise ValueError(
            f"--duplicate-threshold must be in (0, 1], got {args.duplicate_threshold}"
        )
    # DEFER-UNVERIFIED-1: --duplicate-report PATH is the deferral's input
    # shape; standalone the flag takes NO path (the audit writes its own
    # fixed report file). Refuse the ambiguous combination before any work.
    if isinstance(args.duplicate_report, str) and args.defer_source is None:
        raise ValueError(
            "--duplicate-report PATH is the DUP-CHECK-1 input for --defer-source;"
            " the standalone audit takes the bare flag (no path)."
        )
    # TOMB-1 (T3): a malformed request id fails loudly in the SAME pre-work
    # window as the guards above — before the config read, before any lock
    # is taken, before any DB file exists (nothing to roll back because
    # nothing happened). Validated only when the lever is actually used,
    # so the harvest path is untouched.
    if args.open_request is not None:
        _validate_request_id("--open-request", str(args.open_request))
    if args.clear_request is not None:
        _validate_request_id("--clear-request", str(args.clear_request))
    # LEVER-GUARD-1 (TOMB-1 auditor finding 2): one action lever per
    # invocation, harvest knobs harvest-only, dead modifiers refused —
    # the same pre-work contract as the guards above (bounded
    # single-line ValueError BEFORE the config read, before any lock is
    # taken, before any DB file exists — nothing to roll back because
    # nothing happened; see _lever_guard for the action set and the
    # modifier consumption map).
    _lever_guard(args)

    # DBF-G4-RELEASE-GATE: dispatch the two release levers BEFORE the
    # --config read — the release spec is self-contained JSON, the
    # default categories.yaml is never required/read for them (the
    # levers validate their own inputs and raise the same bounded
    # single-line pre-work ValueErrors on any fault; nothing was
    # executed before this point).
    if args.release_build is not None:
        return _run_release_build(str(args.release_build))
    if args.release_gate is not None:
        return _run_release_gate(str(args.release_gate))

    # R-9 (H-5): friendly dependency guards BEFORE any work. A missing
    # PyYAML previously died as AttributeError on the None sentinel.
    if yaml is None:
        raise RuntimeError(
            "`PyYAML` package is required to read the configuration file; install it"
            " with `pip install PyYAML` (see requirements.txt)."
        )

    # R-16 (L-4): one console handler per process, rebound to the
    # current sys.stdout every entry (test harnesses swap the stream).
    _configure_console_logging()

    cfg = validate_config(yaml.safe_load(Path(args.config).read_text(encoding="utf-8")))
    global_cfg = cfg["harvester"]
    categories = cfg["categories"]

    # R-9 (H-5): an unknown --category must fail BEFORE any state/DB/
    # network work — no DB file is created and HfApi() is never called.
    if args.category is not None and args.category not in categories:
        raise ValueError(
            f"Unknown category '{args.category}' in {args.config}"
            f" (available: {', '.join(categories)})"
        )
    target_cats = [args.category] if args.category else list(categories.keys())

    # R-16 (L-8): --unlock is a standalone maintenance action — remove
    # the lock (if present) and exit without touching the DB.
    if args.unlock:
        lock_path = _run_lock_path(global_cfg)
        if lock_path.exists():
            lock_path.unlink()
            LOG.info(f"Removed run lock: {lock_path}")
        else:
            LOG.info(f"No run lock present: {lock_path}")
        return 0

    lock_path = _run_lock_path(global_cfg)

    # P0-2: resolve the split-role policy ONCE per run()-entry, before any
    # branch that consults it (the export gate's HOLDOUT_SPLIT check and
    # every harvest/fallback path below) — the same single-writer shape as
    # the verifier seam: run() is the only writer, so one process running
    # two configs can never inherit the previous run's policy.
    _apply_split_role_policy(global_cfg)

    # TOMB-1: --list-requests is the read-only tombstone inventory -
    # deliberately OUTSIDE the lock-guarded recovery block below: it
    # mutates no request state, so it works while a live run holds the
    # lock (the operator can ask what is open at any time). Opening the
    # state DB runs the additive v11 table migration on pre-TOMB-1
    # databases exactly like every other state-DB entry point; the lever
    # itself writes no tombstone row.
    if args.list_requests:
        state_db = HarvesterStateDB(global_cfg["state_db"])
        try:
            _log_request_tombstones(state_db)
        finally:
            state_db.close()
        return 0

    # ------------------------- R-16 recovery actions (offline, lock-guarded)
    if (
        args.list_deadletters
        or args.recover is not None
        or args.clear_schema_cache
        or args.open_request is not None
        or args.clear_request is not None
    ):
        mode = "recovery"
        if not _acquire_run_lock(lock_path, mode):
            return RUN_EXIT_LOCKED
        try:
            state_db = HarvesterStateDB(global_cfg["state_db"])
            try:
                if args.list_deadletters:
                    placeholders = ", ".join("?" for _ in _RECOVERY_DEAD_LETTER_STATUSES)
                    rows = state_db.conn.execute(
                        "SELECT dataset_id, category, status, attempts, updated_at"
                        f" FROM harvested_datasets WHERE status IN ({placeholders})"
                        " ORDER BY category, dataset_id",
                        _RECOVERY_DEAD_LETTER_STATUSES,
                    ).fetchall()
                    if not rows:
                        LOG.info("No dead-letter/blocked rows in the state DB.")
                    for ds_id, cat, status, attempts, updated_at in rows:
                        LOG.info(
                            f"DEADLETTER {ds_id} [{cat}] status={status}"
                            f" attempts={attempts} updated_at={updated_at}"
                            f" -> recover with: --recover {ds_id}"
                            + (f" --category {cat}" if args.category is None else "")
                        )
                if args.recover is not None:
                    deleted = _recovery_delete_dataset_rows(state_db, args.recover, target_cats)
                    if deleted:
                        LOG.info(
                            f"RECOVERED {args.recover}: deleted {deleted} state row(s)"
                            f" across {len(target_cats)} category(ies) - the next harvest"
                            " re-attempts the dataset (staging is untouched)."
                        )
                    else:
                        LOG.info(
                            f"RECOVER {args.recover}: no state rows found in the scoped"
                            " categories (nothing to do - recovery is idempotent)."
                        )
                if args.clear_schema_cache:
                    deleted = _recovery_clear_schema_cache(state_db, target_cats, args.dataset)
                    if deleted:
                        LOG.info(
                            f"Cleared {deleted} schema-map cache row(s)"
                            + (f" for dataset {args.dataset}" if args.dataset else "")
                            + (f" in {len(target_cats)} scoped category(ies)"
                               if args.category else "")
                            + " - the next eligible harvest re-judges those datasets"
                            " with a fresh LLM consultation."
                        )
                    else:
                        LOG.info("No schema-map cache rows matched the requested scope.")
                # TOMB-1: the request tombstone write levers (ids already
                # pattern-validated before any work). Lock-guarded with
                # this block, offline, idempotent; they never touch
                # dataset state, staging, the ledgers or the views.
                if args.open_request is not None:
                    _record_request_tombstone(state_db, str(args.open_request))
                if args.clear_request is not None:
                    _delete_request_tombstone(state_db, str(args.clear_request))
            finally:
                state_db.close()
        finally:
            _release_run_lock(lock_path)
        return 0

    # ------------------------- P0-3: export gate (lock-guarded, offline)
    if args.decide_license is not None:
        return _run_decide_license(args, global_cfg, target_cats)
    if args.decide_split_role is not None:
        return _run_decide_split_role(args, global_cfg, target_cats)
    # SRC-RETIRE-1: the retirement lever — a standalone lock-guarded
    # action in the same family (it exits after the exclusion; with the
    # documented "combine with nothing else" contract of --recover).
    if args.retire_source is not None:
        return _run_retire_source(args, global_cfg, target_cats)
    # DEFER-UNVERIFIED-1: the recoverable deferral lever — the same
    # standalone family (it exits after the action; "combine with nothing
    # else" except its own flags, --duplicate-report PATH included, which
    # it CONSUMES as input here instead of running the audit).
    if args.defer_source is not None:
        return _run_defer_source(args, global_cfg, target_cats)
    if args.export_check:
        return _run_export_check(args, global_cfg, target_cats)
    # DUP-CHECK-1: the read-only duplicate audit — same standalone family
    # as --export-check (exits after writing its report; documented
    # "combine with nothing else" contract).
    if args.duplicate_report:
        return _run_duplicate_report(args, global_cfg, target_cats)

    # R-11 (M-2): wire the per-category `verifier` values into the
    # R-7 freshness strategy seam BEFORE either mode's loop — the
    # harvest row loop and the --revise re-audit both dispatch through
    # check_freshness. The seam table is first RESET to its
    # import-time snapshot, then every config category is (re)wired: a
    # present verifier selects its strategy and everything else sits
    # at its import-time default — so one process running two configs
    # can never inherit a stale strategy from the previous run's
    # config, not even for a category the new config removed (see
    # _apply_verifier_strategies).
    _apply_verifier_strategies(categories)

    # R-14 (Opt-5): publish the CLI-resolved parallelism settings through
    # the run()-owned seam, right next to the verifier wiring above and
    # with the same single-writer shape: run() is the ONLY writer, it
    # writes once per run()-entry on the main thread BEFORE any pool
    # exists (pools are created inside harvest_category only, and every
    # worker receives resolved values as call arguments — never this
    # table — so no thread reads the seam mid-run). Written BEFORE the
    # mode branch so a second run() in the same process can never
    # inherit the previous run's flags, in either mode; --revise itself
    # is single-threaded by design and consults neither setting.
    RUN_PARALLEL_SETTINGS["workers"] = args.workers
    RUN_PARALLEL_SETTINGS["llm_timeout"] = args.timeout

    # R-16 (carried R-11 audit (e), DEFAULT-BOTH residual): visible
    # defaulting — a config that omits license_missing_policy proceeds
    # under the permissive default; the operator gets one warning line
    # (a PRESENT key, either value, never warns). Harvest mode only:
    # --revise never consults the license gate.
    if not args.revise and "license_missing_policy" not in global_cfg:
        LOG.warning(
            f"license_missing_policy absent from {args.config} — defaulting to"
            f" '{DEFAULT_LICENSE_MISSING_POLICY}' (datasets with no published"
            " license proceed with a license_warning; set"
            ' license_missing_policy: "block" to gate them)'
        )

    # KAGGLE-2: the optional pinned-Kaggle pin list (--kaggle-config) is
    # loaded and schema-validated BEFORE any lock/DB/network work — the
    # same pre-work contract as validate_config above (a bad pin file
    # fails loudly and does no work). LEVER-GUARD-1: the harvest-mode-
    # only rule ("--kaggle-config is a harvest-mode flag") is enforced in
    # the pre-work lever guard, so this flag only ever reaches here in
    # harvest mode — the former post-config --revise refusal is subsumed.
    kaggle_pins: Optional[Dict[str, List[Dict[str, Any]]]] = None
    if args.kaggle_config:
        kaggle_pins = _load_kaggle_datasets_config(
            args.kaggle_config, allowed_categories=categories.keys()
        )

    # HANDOFF-1: the optional discovery-filter config (--discovery-config)
    # is loaded and schema-validated BEFORE any lock/DB/network work — the
    # same pre-work contract as --kaggle-config above (a bad filter file
    # fails loudly and does no work). LEVER-GUARD-1: harvest-mode-only is
    # enforced in the pre-work lever guard (subsuming the former
    # post-config --revise refusal), so this flag only ever reaches here
    # in harvest mode.
    discovery_rules: Optional[Dict[str, Dict[str, Any]]] = None
    if args.discovery_config:
        discovery_rules = _load_discovery_config(
            args.discovery_config, allowed_categories=categories.keys()
        )

    # R-16 (L-8): acquire the run lock for BOTH modes — harvest and
    # --revise write the same staging tree and state DB (the carried
    # R-6 ruling). A held lock logs the refusal line and exits with
    # RUN_EXIT_LOCKED before any work.
    if not _acquire_run_lock(lock_path, "revise" if args.revise else "harvest"):
        return RUN_EXIT_LOCKED

    global SCHEMA_CACHE_READS_ENABLED
    SCHEMA_CACHE_READS_ENABLED = not args.no_schema_cache

    # R-16 (carried R-6 audit (c)): sweep the manifest's own crash-torn
    # temp file — the one .tmp the per-category staging sweeps cannot
    # see (it lives at the output root). Safe under the lock: no peer
    # writer exists, so a .tmp here is residue of a crashed prior run.
    manifest_tmp = Path(global_cfg["output_dir"]) / "harvest_manifest.json.tmp"
    if manifest_tmp.exists():
        manifest_tmp.unlink()
        LOG.warning(f"swept crash-torn manifest temp file: {manifest_tmp.name}")

    try:
        if args.revise:
            # R-6: the revision stage — a corpus-maintenance mode, strictly
            # outside the harvest loop. Offline by design: no HfApi guard,
            # no Hub client, no LLM endpoint, no dataset streams.
            state_db = HarvesterStateDB(global_cfg["state_db"])
            manifest = {
                "run": {
                    "generated_at": datetime.now(timezone.utc).isoformat(),
                    "config": args.config,
                    "category_scope": list(target_cats),
                    "mode": "revise",
                    "harvester_version": HARVESTER_VERSION,
                    "state_schema_version": SCHEMA_VERSION,
                    "categories_failed": 0,
                },
                "categories": [],
                "datasets": [],
                "retention_policy": _RETENTION_POLICY_NOTE,
                "records_saved_semantics": _RECORDS_SAVED_NOTE,
                "scan_semantics": _SCAN_SEMANTICS_NOTE,
                "quarantine_semantics": _QUARANTINE_SEMANTICS_NOTE,
            }
            manifest_path = Path(global_cfg["output_dir"]) / "harvest_manifest.json"
            try:
                for cat in target_cats:
                    try:
                        res = revise_category(cat, global_cfg, state_db)
                        manifest["categories"].append(res)
                        LOG.info(f"Revised '{cat}': {res}")
                    except Exception as exc:
                        # Same per-category isolation contract as harvest.
                        # R-16: sanitized single line (a crafted exception
                        # message must not fake additional console lines).
                        error_text = _sanitize_single_line(
                            f"{type(exc).__name__}: {exc}", 500
                        )
                        manifest["categories"].append({"category": cat, "error": error_text})
                        manifest["run"]["categories_failed"] += 1
                        LOG.error(f"FAILED '{cat}': {error_text}")
                    manifest["datasets"].extend(_category_manifest_entries(state_db, cat))
                    _atomic_write_json(manifest_path, manifest)
            finally:
                state_db.close()
            LOG.info(f"Saved handoff manifest -> {manifest_path}")
            return 1 if manifest["run"]["categories_failed"] else 0

        if HfApi is None:
            raise RuntimeError("`huggingface_hub` package is required to run the live harvester.")

        api = HfApi()
        state_db = HarvesterStateDB(global_cfg["state_db"])

        manifest = {
            "run": {
                # Run identity: generated_at is the run START stamp, constant
                # across the incremental rewrites below.
                "generated_at": datetime.now(timezone.utc).isoformat(),
                "config": args.config,
                "category_scope": list(target_cats),
                "mode": "harvest",
                "harvester_version": HARVESTER_VERSION,
                "state_schema_version": SCHEMA_VERSION,
                "categories_failed": 0,
                # R-14 (Opt-5): the effective parallelism settings of this
                # harvest run — self-describing speed/determinism evidence
                # (which --workers produced this corpus). Harvest mode only:
                # --revise is single-threaded by design and records neither.
                "workers": args.workers,
                "llm_timeout": args.timeout,
            },
            "categories": [],
            "datasets": [],
            "retention_policy": _RETENTION_POLICY_NOTE,
            "records_saved_semantics": _RECORDS_SAVED_NOTE,
            "scan_semantics": _SCAN_SEMANTICS_NOTE,
            "quarantine_semantics": _QUARANTINE_SEMANTICS_NOTE,
        }
        manifest_path = Path(global_cfg["output_dir"]) / "harvest_manifest.json"

        try:
            for cat in target_cats:
                try:
                    # KAGGLE-2: a category with pinned entries in the
                    # --kaggle-config file is harvested through
                    # KaggleSource; every other category takes the EXACT
                    # pre-KAGGLE-2 call — no source argument at all, so
                    # harvest_category builds its HuggingFaceSource from
                    # THIS call's api/dataset_loader arguments and every
                    # existing category/config (and every injected
                    # harvest_category double in the suite) behaves
                    # byte-identically to before.
                    kaggle_source = _category_dataset_source(cat, kaggle_pins)
                    # KAGGLE-2 + HANDOFF-1: the optional source= /
                    # discovery_filter= arguments are passed ONLY when they
                    # have an effect — a category with no pin list and no
                    # discovery rule takes the EXACT pre-HANDOFF-1 call (no
                    # extra kwargs at all), so every existing category/config
                    # (and every injected harvest_category double in the
                    # suite, which pin the 5-positional-argument signature)
                    # behaves byte-identically to before.
                    discovery_rule = (discovery_rules or {}).get(cat)
                    if kaggle_source is not None and discovery_rule is not None:
                        res = harvest_category(
                            cat, categories[cat], global_cfg, api, state_db,
                            source=kaggle_source, discovery_filter=discovery_rule,
                        )
                    elif kaggle_source is not None:
                        res = harvest_category(
                            cat, categories[cat], global_cfg, api, state_db,
                            source=kaggle_source,
                        )
                    elif discovery_rule is not None:
                        res = harvest_category(
                            cat, categories[cat], global_cfg, api, state_db,
                            discovery_filter=discovery_rule,
                        )
                    else:
                        res = harvest_category(
                            cat, categories[cat], global_cfg, api, state_db
                        )
                    manifest["categories"].append(res)
                    # R-12 (M-3): partial discovery failure is loud on the
                    # console too: one or two rank sources failed while at
                    # least one answered, so the category ran, but the
                    # operator must see why its candidate set may be short.
                    # All-sources-failed never reaches here — that path
                    # raises and is handled below. R-16: the line rides the
                    # logging migration; discovery error entries are
                    # newline-sanitized at _describe_exception already.
                    if res.get("discovery_errors"):
                        LOG.warning(
                            f"WARNING '{cat}': {len(res['discovery_errors'])} discovery"
                            " rank source(s) failed: " + "; ".join(res["discovery_errors"])
                        )
                    LOG.info(f"Completed '{cat}': {res}")
                except Exception as exc:
                    # R-9 (H-5): per-category isolation — record the failure
                    # in the manifest and keep the remaining categories
                    # running. KeyboardInterrupt / SystemExit are
                    # BaseExceptions and still abort the whole run.
                    # R-16: sanitized single line (see the revise branch).
                    error_text = _sanitize_single_line(
                        f"{type(exc).__name__}: {exc}", 500
                    )
                    manifest["categories"].append({"category": cat, "error": error_text})
                    manifest["run"]["categories_failed"] += 1
                    LOG.error(f"FAILED '{cat}': {error_text}")
                # Incremental manifest (H-5): rewrite ATOMICALLY after every
                # attempted category, so the file on disk always reflects the
                # completed categories even if a later category (or the
                # process) dies mid-loop. Dataset entries are the category's
                # state-DB rows at this moment — including datasets recorded
                # before a mid-category failure.
                manifest["datasets"].extend(_category_manifest_entries(state_db, cat))
                _atomic_write_json(manifest_path, manifest)
        finally:
            state_db.close()

        LOG.info(f"Saved handoff manifest -> {manifest_path}")
        return 1 if manifest["run"]["categories_failed"] else 0
    finally:
        # R-16 (L-8): release under every exit path — including the
        # RuntimeError guards above and KeyboardInterrupt propagation
        # (a hard SIGKILL leaves the lock behind; that is the stale/
        # --unlock recovery path, documented at the lockfile block).
        _release_run_lock(lock_path)


def main() -> None:
    """
    CLI entry point (call shape unchanged from pre-R-9). The exit code
    surfaces run outcomes for scripting/CI: 0 = every attempted
    category completed (or the offline recovery action succeeded),
    1 = at least one category failed, RUN_EXIT_LOCKED (2) = another
    run holds the lockfile and this instance did no work at all
    (R-16; see run()).
    """
    raise SystemExit(run())


if __name__ == "__main__":
    main()
