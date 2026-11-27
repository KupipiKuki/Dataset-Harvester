"""
Gemma Local Dataset Harvester for NCM Specialist Roster.
- Fetches top-K downloaded, liked, and trending datasets per category from HuggingFace Hub.
- Tracks seen datasets & upstream SHA/last_modified in SQLite to skip repeats and catch updates.
- Uses a local Gemma model (OpenAI-compatible endpoint) to verify relevance and infer column mappings.
- Normalizes records into unified NCM schema: {domain, header, full_code, unit_tests, source_dataset}.
- Hooks into dataset_freshness_auditor (if installed on PYTHONPATH) and writes leak-free train/eval splits.
- Split ownership is global per content (R-4): sha256(full_code) deterministically owns its
  train/eval split via a SQLite content index; exact duplicate content is skipped per category.
"""

import argparse
import ast
import hashlib
import json
import sqlite3
import urllib.request
from datetime import datetime, timezone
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
# Status taxonomy for harvested_datasets.status (R-3).
#
# Keep status strings short and bounded (<= 64 chars, no raw exception text —
# M-6 discipline): detail belongs in schema_json / logs, not in status.
#
#   HARVESTED          Records saved > 0. Terminal until the upstream
#                      (sha, last_modified) pair changes.
#   HARVESTED_EMPTY    Dataset was accepted (non-empty preview, accept gate
#                      passed) but normalize_row yielded zero records (e.g.
#                      hallucinated column, oversize/empty rows). Re-eligible;
#                      capped at MAX_ZERO_YIELD_ATTEMPTS consecutive attempts
#                      on an unchanged (sha, last_modified) pair.
#   SCHEMA_INVALID     Schema map unusable: R-1's parse_schema_map rejected the
#                      LLM reply, or the harvest-site re-validation found
#                      target_col absent from the preview-row keys. Re-eligible
#                      under the same cap as HARVESTED_EMPTY.
#   YIELD_EXHAUSTED    Terminal: MAX_ZERO_YIELD_ATTEMPTS consecutive zero-yield
#                      attempts on an unchanged (sha, last_modified) pair.
#                      Skipped by needs_harvest until sha/last_modified change
#                      (a change also resets the attempts counter).
#   REJECTED_BY_GEMMA  Gemma rejected the dataset. Terminal until the upstream
#                      (sha, last_modified) pair changes.
#   EMPTY_DATASET      Stream produced no preview rows. Re-eligible every run
#                      (retry/backoff semantics are R-5 territory).
#   LOAD_ERROR:*       Dataset stream failed to open (suffix carries error
#                      detail). Re-eligible every run (R-5 territory).
#   GEMMA_ERROR:*      LLM endpoint/transport failure (suffix carries error
#                      detail). Re-eligible every run (R-5 territory).
#
# The `attempts` column counts consecutive zero-yield recordings against the
# current (sha, last_modified) pair; any sha/last_modified change or any
# non-zero-yield status resets it to 0. It is deliberately NOT used to gate
# GEMMA_ERROR/LOAD_ERROR/EMPTY_DATASET re-eligibility (hard fence: those retry
# until R-5 lands backoff/next_eligible_at) — it is a foundation R-5 extends.
# ---------------------------------------------------------------------------

ZERO_YIELD_STATUSES = ("HARVESTED_EMPTY", "SCHEMA_INVALID")
MAX_ZERO_YIELD_ATTEMPTS = 3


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
                status TEXT NOT NULL,
                records_saved INTEGER DEFAULT 0,
                quarantined INTEGER DEFAULT 0,
                schema_json TEXT,
                attempts INTEGER DEFAULT 0,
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
        # Idempotent backfill for DBs upgraded mid-flight from the iteration-1
        # schema: a content_index row means its owning category was written, so
        # mirror it into the presence ledger. INSERT OR IGNORE keeps every
        # repeat open a no-op. (Foreign-category writes made by iteration 1
        # left no row to backfill — such content is re-written at most once
        # more, then deduped normally.)
        self.conn.execute(
            "INSERT OR IGNORE INTO content_category"
            " (content_sha256, category, first_source_dataset, first_seen_at)"
            " SELECT content_sha256, first_category, first_source_dataset, first_seen_at"
            " FROM content_index"
        )
        self.conn.commit()
        self._ensure_attempts_column()

    def _ensure_attempts_column(self) -> None:
        """Lightweight migration: databases created before R-3 lack `attempts`."""
        columns = {row[1] for row in self.conn.execute("PRAGMA table_info(harvested_datasets)")}
        if "attempts" not in columns:
            self.conn.execute("ALTER TABLE harvested_datasets ADD COLUMN attempts INTEGER DEFAULT 0")
            self.conn.commit()

    def needs_harvest(self, dataset_id: str, category: str, sha: Optional[str], last_modified: str) -> bool:
        cur = self.conn.execute(
            "SELECT sha, last_modified, status FROM harvested_datasets WHERE dataset_id=? AND category=?",
            (dataset_id, category),
        )
        row = cur.fetchone()
        if row is None:
            return True
        prev_sha, prev_mod, prev_status = row
        if (
            prev_status in ("HARVESTED", "REJECTED_BY_GEMMA", "YIELD_EXHAUSTED")
            and prev_sha == sha
            and prev_mod == last_modified
        ):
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
    ):
        # R-3 (C-3): capped re-eligibility bookkeeping. `attempts` counts
        # consecutive zero-yield recordings against the current
        # (sha, last_modified) pair; a version change or any non-zero-yield
        # status resets the streak. Error statuses (GEMMA_ERROR/LOAD_ERROR/
        # EMPTY_DATASET) never escalate — retry semantics are R-5 territory.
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
        if status in ZERO_YIELD_STATUSES:
            attempts = (prev_attempts if same_version else 0) + 1
            if attempts >= MAX_ZERO_YIELD_ATTEMPTS:
                status = "YIELD_EXHAUSTED"

        now = datetime.now(timezone.utc).isoformat()
        self.conn.execute(
            """
            INSERT INTO harvested_datasets
                (dataset_id, category, rank_source, sha, last_modified, status, records_saved, quarantined, schema_json, attempts, updated_at)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            ON CONFLICT(dataset_id, category) DO UPDATE SET
                rank_source=excluded.rank_source,
                sha=excluded.sha,
                last_modified=excluded.last_modified,
                status=excluded.status,
                records_saved=excluded.records_saved,
                quarantined=excluded.quarantined,
                schema_json=excluded.schema_json,
                attempts=excluded.attempts,
                updated_at=excluded.updated_at
            """,
            (
                dataset_id,
                category,
                rank_source,
                sha,
                last_modified,
                status,
                records_saved,
                quarantined,
                json.dumps(schema_map or {}),
                attempts,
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


def check_freshness(record: Dict[str, Any], category: str) -> Tuple[bool, List[str]]:
    if HAS_FRESHNESS_AUDITOR:
        if category in ("python", "power_systems"):
            status, reasons = audit_python_record(
                record,
                deprecated_symbols={"append", "iteritems", "np.bool", "np.int"},
                run_strict_deprecation_check=False,
            )
            return (status == "FRESH"), reasons
        if category == "java":
            status, reasons = audit_java_record(record)
            return (status == "FRESH"), reasons

    # Lightweight built-in fallback check when dataset_freshness_auditor is not installed
    if category in ("python", "power_systems"):
        code = record.get("full_code", "")
        try:
            ast.parse(code)
        except SyntaxError as exc:
            return False, [f"SyntaxError: {exc}"]
        for bad in (".iteritems(", "np.bool", "np.int("):
            if bad in code:
                return False, [f"Deprecated API pattern: {bad}"]
    return True, []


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


def fetch_top_datasets(api: Any, search_query: str, top_k: int) -> List[Tuple[str, Any]]:
    """
    Fetches top_k datasets by downloads, likes, and trending_score in order,
    skipping duplicates and gated repos within the discovery pass.
    """
    seen_ids = set()
    ordered: List[Tuple[str, Any]] = []

    for sort_key in ("downloads", "likes", "trending_score"):
        try:
            results = list(api.list_datasets(search=search_query, sort=sort_key, limit=top_k * 2))
        except Exception:
            if sort_key == "trending_score":
                try:
                    results = list(api.list_datasets(search=search_query, sort="trendingScore", limit=top_k * 2))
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

    train_path = out_dir / "train.jsonl"
    eval_path = out_dir / "eval.jsonl"
    quarantine_path = out_dir / "quarantine.jsonl"

    candidates = fetch_top_datasets(api, cat_cfg["search_query"], top_k=global_cfg["top_k"])
    llm_cfg = global_cfg["local_llm"]
    max_rows = global_cfg["max_samples_per_dataset"]
    holdout_ratio = global_cfg["eval_holdout_ratio"]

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

    with (
        open(train_path, "a", encoding="utf-8") as f_train,
        open(eval_path, "a", encoding="utf-8") as f_eval,
        open(quarantine_path, "a", encoding="utf-8") as f_quar,
    ):
        for rank_source, ds_info in candidates:
            summary["datasets_checked"] += 1
            ds_id = ds_info.id
            sha = getattr(ds_info, "sha", None)
            last_mod = str(getattr(ds_info, "last_modified", ""))

            if not state_db.needs_harvest(ds_id, category, sha, last_mod):
                summary["datasets_skipped"] += 1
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
                    state_db.record_result(ds_id, category, rank_source, sha, last_mod, "EMPTY_DATASET")
                    continue
            except Exception as exc:
                state_db.record_result(ds_id, category, rank_source, sha, last_mod, f"LOAD_ERROR: {exc}")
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
                    schema_map={"reason": str(exc)[:500]},
                )
                continue
            except Exception as exc:
                state_db.record_result(ds_id, category, rank_source, sha, last_mod, f"GEMMA_ERROR: {exc}")
                continue

            if schema_map.get("accept") is not True:
                state_db.record_result(
                    ds_id, category, rank_source, sha, last_mod, "REJECTED_BY_GEMMA", schema_map=schema_map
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
                    schema_map={"reason": reason[:500]},
                )
                continue

            saved_count = 0
            quar_count = 0
            # Content shas already reflected in saved_count during this
            # dataset's row loop (freshly written or idempotently confirmed).
            counted_shas = set()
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
                    presence = state_db.lookup_category_occurrence(content_sha, category)
                    if presence is not None:
                        # Exact duplicate of content already written into THIS
                        # category (by this or another dataset, whatever the
                        # global owner): skip the write entirely.
                        summary["duplicates_skipped"] += 1
                        if presence["first_source_dataset"] == ds_id and content_sha not in counted_shas:
                            # Idempotent re-harvest (upstream sha changed, row
                            # content did not): the record is already in the
                            # corpus, written in this category by this dataset,
                            # so it still counts toward records_saved — that
                            # column means "records of this dataset PRESENT IN
                            # THE CORPUS", not "rows written this run". Partial
                            # P7 mitigation — stale-row purging is R-2.
                            saved_count += 1
                            counted_shas.add(content_sha)
                        continue

                    is_fresh, reasons = check_freshness(rec, category)
                    if not is_fresh:
                        rec["audit_failures"] = reasons
                        f_quar.write(json.dumps(rec) + "\n")
                        quar_count += 1
                        summary["quarantined"] += 1
                        continue

                    if not state_db.claim_category_occurrence(content_sha, category, ds_id):
                        # Defensive: another writer claimed this (content,
                        # category) between the read above and this insert —
                        # unreachable single-process, concurrent runs are the
                        # known L-8 gap. Treat as a duplicate, never write.
                        summary["duplicates_skipped"] += 1
                        raced = state_db.lookup_category_occurrence(content_sha, category)
                        if (
                            raced is not None
                            and raced["first_source_dataset"] == ds_id
                            and content_sha not in counted_shas
                        ):
                            saved_count += 1
                            counted_shas.add(content_sha)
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
                    counted_shas.add(content_sha)

                    if split == "eval":
                        f_eval.write(json.dumps(rec) + "\n")
                        summary["eval_rows"] += 1
                    else:
                        f_train.write(json.dumps(rec) + "\n")
                        summary["train_rows"] += 1
                    saved_count += 1

            # R-3 (C-3): an accepted dataset with a non-empty preview that yields
            # zero records must NOT be recorded as HARVESTED — needs_harvest
            # would skip it forever. HARVESTED_EMPTY stays re-eligible (capped
            # via the attempts counter in HarvesterStateDB.record_result).
            harvest_status = "HARVESTED" if saved_count > 0 else "HARVESTED_EMPTY"
            state_db.record_result(
                ds_id,
                category,
                rank_source,
                sha,
                last_mod,
                harvest_status,
                records_saved=saved_count,
                quarantined=quar_count,
                schema_map=schema_map,
            )
            if harvest_status == "HARVESTED":
                summary["datasets_harvested"] += 1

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
