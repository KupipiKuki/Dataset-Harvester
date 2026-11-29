#!/usr/bin/env python3
"""Live-run preflight for the Gemma dataset harvester.

Checks everything that can fail *before* a real harvest touches the Hub or the
local model. Prints one PASS/FAIL/INFO line per check and exits non-zero if any
blocking check fails.

Usage
-----
    python live/preflight.py --config categories.yaml
    python live/preflight.py --config live/smoke_categories.yaml --chat

`--chat` additionally sends one tiny chat completion (few tokens) to prove the
model answers, not just that the server lists it. Use it for the smoke config;
skip it for a production config if you want zero model calls.

Exit codes: 0 all blocking checks pass; 1 otherwise.
"""

from __future__ import annotations

import argparse
import importlib.util
import json
import os
import shutil
import urllib.error
import urllib.request
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parents[1]
RESULTS: list[tuple[str, bool, str]] = []


def record(kind: str, ok: bool, message: str) -> None:
    RESULTS.append((kind, ok, message))
    print(f"[{kind:<5}] {'PASS' if ok else 'FAIL'}  {message}")


def info(message: str) -> None:
    RESULTS.append(("INFO", True, message))
    print(f"[INFO ]       {message}")


def http_json(url: str, payload: dict | None = None, timeout: float = 8.0):
    data = None if payload is None else json.dumps(payload).encode("utf-8")
    req = urllib.request.Request(
        url, data=data,
        headers={"Content-Type": "application/json",
                 "Authorization": "Bearer local-no-key"},
        method="GET" if payload is None else "POST",
    )
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        return json.loads(resp.read().decode("utf-8"))


def derive_max_chars(seq_len: int) -> int:
    """Mirror the shipped formula: clamp(seq_len * 4, 200, 8000)."""
    return max(200, min(8000, seq_len * 4))


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__,
                                 formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--config", required=True, help="path to categories.yaml")
    ap.add_argument("--chat", action="store_true",
                    help="send one tiny chat completion to prove the model answers")
    ap.add_argument("--min-free-gb", type=float, default=2.0)
    args = ap.parse_args()

    cfg_path = Path(args.config)
    if not cfg_path.is_absolute():
        cfg_path = (Path.cwd() / cfg_path).resolve()

    print(f"repo:   {ROOT}")
    print(f"config: {cfg_path}\n")

    # --- 1. config ---------------------------------------------------------
    try:
        config = yaml.safe_load(cfg_path.read_text(encoding="utf-8"))
        harvester = config["harvester"]
        categories = config["categories"]
        record("config", True, f"parsed; {len(categories)} category(ies)")
    except Exception as exc:  # noqa: BLE001 - report, do not crash
        record("config", False, f"cannot load {cfg_path}: {exc}")
        return 1

    required = ("output_dir", "state_db", "local_llm")
    missing = [k for k in required if k not in harvester]
    record("config", not missing,
           "required keys present" if not missing else f"missing keys: {missing}")
    if missing:
        return 1

    llm = harvester["local_llm"]
    base_url = str(llm["base_url"]).rstrip("/")
    model = str(llm["model"])
    info(f"model={model}  base_url={base_url}")

    # --- 2. endpoint + model list -----------------------------------------
    try:
        listing = http_json(f"{base_url}/models")
        ids = [m.get("id", "") for m in listing.get("data", [])]
        record("http", True, f"{base_url}/models reachable ({len(ids)} model(s))")
    except (urllib.error.URLError, OSError, ValueError) as exc:
        record("http", False, f"{base_url}/models unreachable: {exc}")
        ids = []

    if ids:
        if model in ids:
            record("model", True, f"{model} is listed")
        else:
            near = [i for i in ids if i.split(":")[0] == model.split(":")[0]]
            record("model", False,
                   f"{model} not listed; similar: {near or ids[:8]}")
        info("available: " + ", ".join(ids[:12]))

    # --- 3. optional chat round-trip --------------------------------------
    if args.chat and ids and model in ids:
        try:
            reply = http_json(f"{base_url}/chat/completions", {
                "model": model,
                "messages": [{"role": "user", "content": "Reply with the single word: ok"}],
                # Reasoning models spend tokens before the visible answer; a
                # tiny cap (e.g. 8) leaves content empty. 128 is enough for a
                # short think plus the answer, at ~11 tok/s on a 31B Q4.
                "max_tokens": 128,
                "temperature": 0,
            }, timeout=180.0)
            text = (reply.get("choices", [{}])[0].get("message", {}).get("content") or "")
            text = text.strip()
            record("chat", bool(text), f"completion returned {text[:40]!r}")
        except Exception as exc:  # noqa: BLE001
            record("chat", False, f"chat completion failed: {exc}")

    # --- 4. python dependencies -------------------------------------------
    datasets_spec = importlib.util.find_spec("datasets")
    if datasets_spec is None:
        record("deps", False, "`datasets` is not importable (pip install datasets)")
    else:
        import datasets  # noqa: PLC0415
        record("deps", True, f"datasets {datasets.__version__} importable")

    auditor = importlib.util.find_spec("dataset_freshness_auditor")
    info("dataset_freshness_auditor: "
         + ("importable" if auditor else "not installed (stub world only)"))

    # --- 5. output paths + disk -------------------------------------------
    output_dir = (ROOT / harvester["output_dir"]).resolve()
    state_db = (ROOT / harvester["state_db"]).resolve()
    for label, path in (("output", output_dir), ("state_db", state_db)):
        parent = path if path.is_dir() else path.parent
        writable = os.access(parent if parent.exists() else parent.parent, os.W_OK)
        record("paths", writable, f"{label}: {path} (parent writable={writable})")

    free_gb = shutil.disk_usage(ROOT).free / (1024 ** 3)
    record("disk", free_gb >= args.min_free_gb,
           f"{free_gb:.1f} GB free (need >= {args.min_free_gb} GB)")

    # --- 6. config summary -------------------------------------------------
    allow = harvester.get("license_allowlist", [])
    info(f"license allowlist: {len(allow)} pattern(s); "
         f"missing-license policy: {harvester.get('license_missing_policy', 'allow')}")
    info("categories: " + ", ".join(
        f"{name}(seq_len={c.get('seq_len', '?')}->{derive_max_chars(int(c.get('seq_len', 256)))} chars)"
        for name, c in categories.items()))
    info(f"top_k={harvester.get('top_k')}  "
         f"max_samples_per_dataset={harvester.get('max_samples_per_dataset')}")

    blocking = [r for r in RESULTS if r[0] in
                {"config", "http", "model", "chat", "deps", "paths", "disk"}
                and not r[1]]
    print()
    if blocking:
        print(f"PREFLIGHT: FAIL ({len(blocking)} blocking check(s))")
        return 1
    print("PREFLIGHT: PASS")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
