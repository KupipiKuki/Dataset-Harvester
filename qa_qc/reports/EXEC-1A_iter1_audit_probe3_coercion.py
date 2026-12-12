"""AUDITOR probe 3 — manifest census coercion robustness (read-only)."""
import sys

cases = [
    {"test_payload_census": {"io_pairs": 3, "other": 0}},
    {"test_payload_census": {"io_pairs": True}},
    {"test_payload_census": {"io_pairs": -1}},
    {"test_payload_census": {"io_pairs": "5"}},
    {"test_payload_census": {"io_pairs": 3.5}},
    {"test_payload_census": {}},
    {"test_payload_census": "nope"},
    {"test_payload_census": {"weird": 7}},
    {"test_payload_census": {1: 3}},  # non-str key survives via str()
]

for c in cases:
    payload = dict(c)
    raw = payload.get("test_payload_census")
    out = None
    try:
        if isinstance(raw, dict) and raw:
            counts = {
                str(k): int(v) for k, v in raw.items()
                if isinstance(v, int) and not isinstance(v, bool) and v >= 0
            }
            if counts:
                out = counts
    except Exception as e:
        out = f"RAISED {e!r}"
    print(f"in={c['test_payload_census']!r:?<42} -> {out}")
