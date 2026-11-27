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
- Freshness checking is AST-based (R-7): deprecation detection walks the
  parsed code, so docstring/string/comment mentions of deprecated APIs never
  quarantine; one shared DEPRECATED_SYMBOLS list drives BOTH the built-in
  detector and the external dataset_freshness_auditor hook.
- License compliance (R-8): discovery requests cardData so each dataset's
  upstream license is captured into the state DB (`license` column, schema
  v4) and exposed via dataset_row; `license_allowlist` (fnmatch patterns,
  case-insensitive) plus `license_missing_policy` (allow|block) gate each
  candidate BEFORE any stream-open or LLM call — a disallowed license, or
  an unpublished one under policy=block, records the terminal
  LICENSE_BLOCKED status without consuming the retry streak.
"""

import argparse
import ast
import fnmatch
import hashlib
import json
import os
import re
import sqlite3
import urllib.request
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any, Callable, Dict, Iterable, List, Optional, Tuple

try:
    import yaml
except ImportError:
    yaml = None

try:
    from datasets import load_dataset as hf_load_dataset
except ImportError:
    hf_load_dataset = None

try:
    from huggingface_hub import HfApi
except ImportError:
    HfApi = None

# Optional hook into your existing dataset_freshness_auditor package
try:
    from dataset_freshness_auditor.scripts.audit_and_revise import audit_python_record
    from dataset_freshness_auditor.scripts.multilang_auditors import audit_java_record
    HAS_FRESHNESS_AUDITOR = True
except ImportError:
    HAS_FRESHNESS_AUDITOR = False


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


def parse_schema_map(raw: Any, preview_columns: Optional[Iterable[str]] = None) -> Dict[str, Any]:
    """
    Single choke point for parsing/validating a Gemma schema-map reply.

    Handles markdown fences (```json ... ``` and bare ``` ... ```), surrounding
    prose, stringified booleans ("true"/"false"), "null" column strings, and
    hallucinated column names (validated against `preview_columns`, the union of
    keys across the sample rows). Returns a canonical map with literal types;
    raises SchemaMapError with a concrete bounded message on any violation.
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
# Operator recovery (carried R-3/R-5; a CLI flag is R-16 territory):
#   YIELD_EXHAUSTED / ERROR_EXHAUSTED / EMPTY_DATASET rows are skipped until
#   the upstream version changes. To force a re-attempt on the SAME version,
#   delete the row — recovery is idempotent and never loses corpus content
#   (deleting a row never deletes staging; the next harvest re-runs the
#   dataset, rewrites the current version's staging, and compaction rebuilds
#   the corpus from staging):
#     DELETE FROM harvested_datasets WHERE dataset_id = ? AND category = ?;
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
# 4 = R-8 license capture (`license` column, populated on every recording).
SCHEMA_VERSION = 4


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
    ):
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

    # NOTE (QAQC iter-1, non-blocking): both content methods commit per record
    # (fsync per row) — fine at current volumes; concurrent-run races are the
    # known single-process L-8 scope, not addressed here.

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

    def dataset_row(self, dataset_id: str, category: str) -> Optional[Dict[str, Any]]:
        """The harvested_datasets row for (dataset_id, category), or None."""
        cur = self.conn.execute(
            "SELECT dataset_id, category, rank_source, sha, last_modified, license, status,"
            " records_saved, quarantined, schema_json, attempts, next_eligible_at, updated_at"
            " FROM harvested_datasets WHERE dataset_id=? AND category=?",
            (dataset_id, category),
        )
        row = cur.fetchone()
        if row is None:
            return None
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


def _gemma_chat_completion(model: str, base_url: str, api_key: str, messages: List[Dict[str, str]]) -> str:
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

    with urllib.request.urlopen(req, timeout=60) as resp:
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
) -> Dict[str, Any]:
    compact_samples = [{k: str(v)[:350] for k, v in row.items()} for row in sample_rows[:3]]
    user_msg = (
        f"Target Category: {category} (modality: {modality})\n"
        f"Dataset ID: {dataset_id}\n"
        f"Sample Rows:\n{json.dumps(compact_samples, indent=2)}"
    )
    preview_columns = sorted({key for row in sample_rows[:3] for key in row})
    system_msg = {"role": "system", "content": GEMMA_SCHEMA_PROMPT}

    content = _gemma_chat_completion(model, base_url, api_key, [system_msg, {"role": "user", "content": user_msg}])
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
        repaired = _gemma_chat_completion(model, base_url, api_key, [system_msg, {"role": "user", "content": repair_msg}])
        try:
            return parse_schema_map(repaired, preview_columns)
        except SchemaMapError as exc2:
            raise SchemaMapError(f"schema map invalid after repair attempt: {exc2}") from exc2


def slice_python_functions(source_code: str, max_lines: int = 40) -> List[Tuple[str, str]]:
    """Extracts standalone Python functions (header, full_code) within NCM window bounds."""
    try:
        tree = ast.parse(source_code)
    except SyntaxError:
        return []

    lines = source_code.splitlines()
    results = []
    for node in tree.body:
        if isinstance(node, ast.FunctionDef) and node.body:
            start, end = node.lineno - 1, node.end_lineno
            if 4 <= (end - start) <= max_lines:
                body_start = node.body[0].lineno - 1
                if (
                    isinstance(node.body[0], ast.Expr)
                    and isinstance(node.body[0].value, ast.Constant)
                    and isinstance(node.body[0].value.value, str)
                ):
                    body_start = node.body[0].end_lineno
                header = "\n".join(lines[start:body_start]).strip()
                full_code = "\n".join(lines[start:end]).strip()
                if header and body_start < end:
                    results.append((header, full_code))
    return results


def normalize_row(
    row: Dict[str, Any],
    category: str,
    dataset_id: str,
    schema_map: Dict[str, Any],
    max_chars: int = 1200,
) -> List[Dict[str, Any]]:
    # Defensive coercion: normalize_row may be called with raw untrusted schema
    # dicts (e.g. stringified booleans / "null" column names from the LLM).
    target_col = _coerce_llm_column_lenient(schema_map.get("target_col"))
    header_col = _coerce_llm_column_lenient(schema_map.get("header_col"))
    test_col = _coerce_llm_column_lenient(schema_map.get("test_col"))
    is_raw_code_file = _coerce_llm_bool_lenient(schema_map.get("is_raw_code_file", False))

    if not target_col or target_col not in row:
        return []

    raw_target = str(row[target_col] or "").strip()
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


# R-11 SEAM (strategy interface, deliberately NOT wired to config yet):
# FRESHNESS_STRATEGIES maps each category to a strategy NAME; the registry
# maps names to checkers. A per-category `verifier` config value
# (categories.yaml key, dead today under M-2) can later select the strategy
# by overriding this mapping before the row loop, e.g.
# FRESHNESS_STRATEGIES[category] = cat_cfg["verifier"]. No config key is
# read here — R-11 owns the wiring; this is only the seam.
FRESHNESS_STRATEGIES: Dict[str, str] = {
    "python": "python_ast",
    "power_systems": "python_ast",
    "java": "java_external",
}
FRESHNESS_STRATEGY_REGISTRY: Dict[str, Callable[[Dict[str, Any]], Tuple[bool, List[str]]]] = {
    "python_ast": _freshness_python_ast,
    "java_external": _freshness_java_external,
    "passthrough": _freshness_passthrough,
}


def check_freshness(record: Dict[str, Any], category: str) -> Tuple[bool, List[str]]:
    """
    Freshness gate for one normalized record, consumed in the harvest row
    loop BEFORE any staging write. Signature (record, category) ->
    (is_fresh, reasons) is unchanged from the baseline. Dispatches through
    the R-11 strategy seam; unknown categories pass through fresh.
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
#
# Every record gains `sha` (the dataset revision it was harvested from; the
# documented sentinel "unknown" is used ONLY when the Hub genuinely provides
# no sha) and `harvested_at` (UTC ISO timestamp of the staging write).
# Re-harvesting a dataset at a new sha purges its superseded staging (corpus
# and quarantine), so compacted output contains zero stale-version rows — the
# "revise to the latest version" guarantee the append-era layout broke.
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


def _record_content_sha(record: Dict[str, Any]) -> Optional[str]:
    """Content identity of a staged record; None when it has no full_code."""
    code = record.get("full_code")
    if not isinstance(code, str) or not code:
        return None
    return _content_sha256(code)


def _read_jsonl(path: Path) -> List[Dict[str, Any]]:
    """
    Tolerant JSONL read: blank or malformed lines (crash-torn writes from
    older runs) and non-object lines are skipped, never fatal.
    """
    if not path.exists():
        return []
    records: List[Dict[str, Any]] = []
    for line in path.read_text(encoding="utf-8").splitlines():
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
    """First record of a JSONL file, or None (missing/empty/unreadable)."""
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
    """
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_name(path.name + ".tmp")
    with open(tmp, "w", encoding="utf-8") as fh:
        for rec in records:
            fh.write(json.dumps(rec) + "\n")
        fh.flush()
        os.fsync(fh.fileno())
    os.replace(tmp, path)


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


def _reconcile_staging_versions(out_dir: Path, category: str, state_db: HarvesterStateDB) -> None:
    """
    R-2 self-healing: drop staging files left behind by a run that crashed
    between its staging write and the superseded-version purge. A staging
    file is definitely superseded when the state DB records a COMPLETED
    harvest (status HARVESTED) of the same dataset at a different revision
    AND that authorized revision's staging file physically exists (never
    delete content when the authorized file is missing — externally
    corrupted states stay conservative).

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
    staging_dir = out_dir / "staging"
    if not staging_dir.exists():
        return
    for class_dir in (staging_dir, staging_dir / "quarantine"):
        if not class_dir.exists():
            continue
        for path in list(class_dir.glob("*.jsonl")):
            record = _first_record(path)
            if record is None:
                continue  # unattributable: leave it (compaction still reads it)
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
    R-2 (C-2): materialize train/eval/quarantine.jsonl from the staging set.

    - Staging is the source of truth; the split files are derived views,
      rewritten atomically (write-temp-then-replace), so a crash mid-
      compaction can never leave a torn split file — the next run's
      start-of-category compaction heals it.
    - Content-level dedup: identical sha256(full_code) is physically
      impossible to duplicate in the materialized output (compaction is the
      ultimate dedup authority — it also collapses any staging duplicates).
    - The split side of every record comes from its content_index ownership
      claim (stored split wins, R-4 invariant); claimless content (legacy
      migration) is assigned and claimed here. content_index is NEVER
      rebuilt or purged.
    - The content_category presence ledger is rebuilt from this category's
      materialized corpus — a derived cache — which structurally repairs
      phantom presence rows (claims with no physical backing).
    - Called at category start (reconcile a crashed prior run) and at
      category end (files are current when harvest_category returns).
    """
    corpus: Dict[str, Dict[str, Any]] = {}
    for path in _corpus_staging_files(out_dir):
        for rec in _read_jsonl(path):
            content_sha = _record_content_sha(rec)
            if content_sha is None or content_sha in corpus:
                continue
            corpus[content_sha] = rec

    train_records: List[Dict[str, Any]] = []
    eval_records: List[Dict[str, Any]] = []
    presence_rows: List[Tuple[str, str, str, str]] = []
    now = datetime.now(timezone.utc).isoformat()
    for content_sha, rec in corpus.items():
        claim = state_db.lookup_content(content_sha)
        if claim is not None:
            split = claim["split"]
        else:
            split = "eval" if is_eval_holdout(rec, holdout_ratio) else "train"
            state_db.claim_content(content_sha, split, str(rec.get("source_dataset") or "unknown"), category)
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

    _atomic_write_jsonl(out_dir / "train.jsonl", train_records)
    _atomic_write_jsonl(out_dir / "eval.jsonl", eval_records)
    _atomic_write_jsonl(out_dir / "quarantine.jsonl", quarantine_records)
    state_db.rebuild_category_presence(category, presence_rows)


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
# the missing-license policy below. requirements.txt is deliberately
# untouched (R-16 owns pinning; flag only).
#
# Matching: fnmatch patterns, case-insensitive (both sides lowercased;
# fnmatchcase avoids the platform-dependent normcase of fnmatch.fnmatch).
# A multi-license dataset (card `license: [a, b]`, joined "a | b") passes
# only when EVERY listed license matches — a dataset partly under a
# disallowed license is blocked. Config validation proper is R-9: missing
# keys fall back to the permissive defaults below.
# ---------------------------------------------------------------------------

# Default permissive allowlist (auditor-ruled composition). NOTE: "cc-by*"
# is deliberately broad — it also matches -nc-/-sa- variants; operators
# tightening compliance narrow it in categories.yaml. "other" and
# "public-domain" cover the Hub's generic tags for unclassified/public
# content.
DEFAULT_LICENSE_ALLOWLIST = (
    "mit",
    "apache-2.0",
    "bsd-*",
    "cc-by*",
    "cc0-*",
    "public-domain",
    "unlicense",
    "other",
)
DEFAULT_LICENSE_MISSING_POLICY = "allow"
# "cardData" carries the license (DatasetCardData.license on hub 1.x); the
# other three keep the discovery contract intact under expand.
_LICENSE_EXPAND_PROPERTIES = ("cardData", "gated", "lastModified", "sha")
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
    (fail-open, consistent with the corrupt-timer policy; R-9 owns real
    config validation).
    """
    if isinstance(raw, str):
        patterns = [raw]
    elif isinstance(raw, (list, tuple)):
        patterns = [str(item).strip() for item in raw]
    else:
        patterns = list(DEFAULT_LICENSE_ALLOWLIST)
    cleaned = [pattern for pattern in patterns if pattern]
    return cleaned or list(DEFAULT_LICENSE_ALLOWLIST)


def _list_datasets_enriched(api: Any, search_query: str, sort_key: str, limit: int) -> Any:
    """
    list_datasets with license enrichment (expand=["cardData", ...]).

    Falls back to the plain unenriched call on TypeError — the signature
    every test double and pre-expand hub version presents — so discovery
    never breaks when the kwarg is unsupported; those datasets simply
    carry no license (license_missing_policy then applies). Any other
    exception (network, HTTP) propagates to the caller's existing
    per-rank-source handling unchanged.
    """
    try:
        return api.list_datasets(
            search=search_query,
            sort=sort_key,
            limit=limit,
            expand=list(_LICENSE_EXPAND_PROPERTIES),
        )
    except TypeError:
        return api.list_datasets(search=search_query, sort=sort_key, limit=limit)


def fetch_top_datasets(api: Any, search_query: str, top_k: int) -> List[Tuple[str, Any]]:
    """
    Fetches top_k datasets by downloads, likes, and trending_score in order,
    skipping duplicates and gated repos within the discovery pass.

    R-8: each rank source is requested through _list_datasets_enriched so
    the returned DatasetInfo objects carry cardData (license) where the
    installed hub version supports it; unsupported expand signatures
    degrade transparently to the plain call.
    """
    seen_ids = set()
    ordered: List[Tuple[str, Any]] = []

    for sort_key in ("downloads", "likes", "trending_score"):
        try:
            results = list(_list_datasets_enriched(api, search_query, sort_key, top_k * 2))
        except Exception:
            if sort_key == "trending_score":
                try:
                    results = list(_list_datasets_enriched(api, search_query, "trendingScore", top_k * 2))
                except Exception:
                    continue
            else:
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


def harvest_category(
    category: str,
    cat_cfg: Dict[str, Any],
    global_cfg: Dict[str, Any],
    api: Any,
    state_db: HarvesterStateDB,
    dataset_loader: Optional[Callable[..., Iterable[Dict[str, Any]]]] = None,
) -> Dict[str, Any]:
    loader = dataset_loader or hf_load_dataset
    if loader is None:
        raise RuntimeError("`datasets` package is required when no custom dataset_loader is supplied.")

    out_dir = Path(global_cfg["output_dir"]) / category
    out_dir.mkdir(parents=True, exist_ok=True)

    candidates = fetch_top_datasets(api, cat_cfg["search_query"], top_k=global_cfg["top_k"])
    llm_cfg = global_cfg["local_llm"]
    max_rows = global_cfg["max_samples_per_dataset"]
    holdout_ratio = global_cfg["eval_holdout_ratio"]
    # R-8 (H-4): license gate config. Missing keys fall back to the
    # permissive module defaults; schema validation proper is R-9.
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
    }

    # R-2 (C-2): versioned outputs. The staging directory
    # <out>/<category>/staging/ is the source of truth; train/eval/
    # quarantine.jsonl are materialized views of it. Compaction runs at
    # category start (self-healing: legacy-tree ingestion, crashed-run
    # staging reconciliation, torn materializations, phantom presence rows)
    # and again at category end so the files are current when
    # harvest_category returns.
    _migrate_legacy_tree(out_dir, category, state_db)
    _reconcile_staging_versions(out_dir, category, state_db)
    _compact_category(out_dir, category, state_db, holdout_ratio)

    for rank_source, ds_info in candidates:
        summary["datasets_checked"] += 1
        ds_id = ds_info.id
        sha = getattr(ds_info, "sha", None)
        last_mod = str(getattr(ds_info, "last_modified", ""))

        if not state_db.needs_harvest(ds_id, category, sha, last_mod):
            summary["datasets_skipped"] += 1
            continue

        # R-8 (H-4): license gate — the earliest skip point where a state-DB
        # recording is possible (post needs_harvest, pre stream-open/LLM, so
        # a blocked license spends neither). The license rides on the
        # discovery object (cardData enrichment; None when discovery could
        # not supply one — legacy hubs / test doubles). LICENSE_BLOCKED is
        # terminal-for-this-version (R-5 taxonomy): re-enabled only by an
        # upstream version change, never by a timer or attempt cap.
        license_value = _extract_dataset_license(ds_info)
        license_note: Dict[str, Any] = {}
        if license_value is None:
            if block_missing_license:
                state_db.record_result(
                    ds_id,
                    category,
                    rank_source,
                    sha,
                    last_mod,
                    "LICENSE_BLOCKED",
                    schema_map={"reason": "license information unavailable; blocked by license_missing_policy=block"},
                    license=None,
                )
                continue
            # Permissive missing-license policy: proceed, but mark every
            # recording for this dataset with a visible warning.
            license_note["license_warning"] = (
                "license information unavailable; proceeded under license_missing_policy=allow"
            )
        elif not _license_allowed(license_value, license_allowlist):
            state_db.record_result(
                ds_id,
                category,
                rank_source,
                sha,
                last_mod,
                "LICENSE_BLOCKED",
                schema_map={"reason": f"license {license_value!r} not matched by license_allowlist"[:500]},
                license=license_value,
            )
            continue

        try:
            stream = loader(ds_id, split="train", streaming=True)
            preview_rows = []
            iterator = iter(stream)
            for _ in range(3):
                try:
                    preview_rows.append(next(iterator))
                except StopIteration:
                    break
            if not preview_rows:
                state_db.record_result(
                    ds_id,
                    category,
                    rank_source,
                    sha,
                    last_mod,
                    "EMPTY_DATASET",
                    schema_map=license_note or None,
                    license=license_value,
                )
                continue
        except Exception as exc:
            # NOTE (QAQC R-2 iter1, non-blocking): after a pre-row-loop
            # failure the DB row's sha describes the FAILED version, while
            # the physical corpus still holds the previous version's
            # staging. Harmless by construction: reconcile only acts on
            # status HARVESTED, and needs_harvest re-runs this dataset.
            # R-5/M-6: short code in status; bounded detail in schema_json.
            state_db.record_result(
                ds_id,
                category,
                rank_source,
                sha,
                last_mod,
                "LOAD_ERROR",
                schema_map={**license_note, "error_detail": str(exc)[:500]},
                license=license_value,
            )
            continue

        try:
            schema_map = ask_gemma_schema_map(
                dataset_id=ds_id,
                category=category,
                modality=cat_cfg["modality"],
                sample_rows=preview_rows,
                model=llm_cfg["model"],
                base_url=llm_cfg["base_url"],
                api_key=llm_cfg["api_key"],
            )
        except SchemaMapError as exc:
            state_db.record_result(
                ds_id,
                category,
                rank_source,
                sha,
                last_mod,
                "SCHEMA_INVALID",
                schema_map={**license_note, "reason": str(exc)[:500]},
                license=license_value,
            )
            continue
        except Exception as exc:
            # R-5/M-6: short code in status; bounded detail in schema_json
            # (the pre-R-5 form embedded str(exc) into the status column).
            state_db.record_result(
                ds_id,
                category,
                rank_source,
                sha,
                last_mod,
                "GEMMA_ERROR",
                schema_map={**license_note, "error_detail": str(exc)[:500]},
                license=license_value,
            )
            continue

        if schema_map.get("accept") is not True:
            state_db.record_result(
                ds_id,
                category,
                rank_source,
                sha,
                last_mod,
                "REJECTED_BY_GEMMA",
                schema_map={**license_note, **schema_map},
                license=license_value,
            )
            summary["datasets_rejected"] += 1
            continue

        # R-3 (C-3): re-validate the schema map against the preview-row key
        # union BEFORE consuming rows, regardless of the map's provenance
        # (parse_schema_map output or an injected/monkeypatched return). An
        # accept=true map whose target_col is absent from the rows would
        # make every normalize_row call yield nothing.
        target_col = schema_map.get("target_col")
        preview_keys = {key for row in preview_rows for key in row}
        if not isinstance(target_col, str) or target_col not in preview_keys:
            reason = (
                f"target_col {repr(target_col)[:120]} not present in dataset rows "
                f"(available: {', '.join(sorted(preview_keys))[:200]})"
            )
            state_db.record_result(
                ds_id,
                category,
                rank_source,
                sha,
                last_mod,
                "SCHEMA_INVALID",
                schema_map={**license_note, "reason": reason[:500]},
                license=license_value,
            )
            continue

        saved_count = 0
        quar_count = 0
        # R-5 (carried R-4): per-dataset duplicate-skip count — the signal
        # for the dup-aware status below. (summary["duplicates_skipped"]
        # stays the run-level counter; per-dataset visibility is R-9.)
        dup_skip_count = 0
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
        all_rows = list(preview_rows)
        for _ in range(max_rows * 2):
            try:
                all_rows.append(next(iterator))
            except StopIteration:
                break

        for raw_row in all_rows:
            if saved_count >= max_rows:
                break
            norm_records = normalize_row(raw_row, category, ds_id, schema_map)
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
                    continue
                presence = state_db.lookup_category_occurrence(content_sha, category)
                if presence is not None:
                    # Exact duplicate of content already written into THIS
                    # category (by this or another dataset, whatever the
                    # global owner): skip the write entirely.
                    summary["duplicates_skipped"] += 1
                    dup_skip_count += 1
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

        # Stage-then-claim (R-2, handoff (a)): durable atomic staging
        # writes FIRST (fsync + os.replace)...
        if pending_records:
            _atomic_write_jsonl(_corpus_staging_path(out_dir, ds_id, sha), pending_records)
        if pending_quarantine:
            _atomic_write_jsonl(_quarantine_staging_path(out_dir, ds_id, sha), pending_quarantine)
        # ...then purge this dataset's superseded staging (corpus AND
        # quarantine classes) so compacted output cannot carry
        # stale-version rows; the purge precedes record_result, so the
        # DB only ever commits a version whose staging is consistent...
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
        state_db.record_result(
            ds_id,
            category,
            rank_source,
            sha,
            last_mod,
            harvest_status,
            records_saved=saved_count,
            quarantined=quar_count,
            schema_map={**license_note, **schema_map},
            license=license_value,
        )
        if harvest_status == "HARVESTED":
            summary["datasets_harvested"] += 1

    # R-2 (C-2): materialize the split files from the final staging set so
    # they are current the moment harvest_category returns (probe P7 reads
    # them immediately after the re-harvest).
    _compact_category(out_dir, category, state_db, holdout_ratio)

    return summary


def main():
    parser = argparse.ArgumentParser(description="Run Gemma-driven HuggingFace dataset harvester for NCM.")
    parser.add_argument("--config", type=str, default="categories.yaml", help="Path to categories.yaml")
    parser.add_argument("--category", type=str, default=None, help="Run a single category (default: all)")
    args = parser.parse_args()

    if HfApi is None:
        raise RuntimeError("`huggingface_hub` package is required to run the live harvester.")

    cfg = yaml.safe_load(Path(args.config).read_text(encoding="utf-8"))
    global_cfg = cfg["harvester"]
    categories = cfg["categories"]

    api = HfApi()
    state_db = HarvesterStateDB(global_cfg["state_db"])

    target_cats = [args.category] if args.category else list(categories.keys())
    manifest = {"generated_at": datetime.now(timezone.utc).isoformat(), "categories": []}

    try:
        for cat in target_cats:
            if cat not in categories:
                raise ValueError(f"Unknown category '{cat}' in {args.config}")
            res = harvest_category(cat, categories[cat], global_cfg, api, state_db)
            manifest["categories"].append(res)
            print(f"Completed '{cat}': {res}")
    finally:
        state_db.close()

    manifest_path = Path(global_cfg["output_dir"]) / "harvest_manifest.json"
    manifest_path.parent.mkdir(parents=True, exist_ok=True)
    manifest_path.write_text(json.dumps(manifest, indent=2) + "\n", encoding="utf-8")
    print(f"Saved handoff manifest -> {manifest_path}")


if __name__ == "__main__":
    main()
