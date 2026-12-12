"""Auditor probe 3: surface-sha invariance (same record under python_ast and
io_exec), and taxonomy/schema untouched. Crafted only."""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))
import gemma_dataset_harvester as gh

rec = {
    "domain": "python",
    "header": {},
    "full_code": "s = input()\nprint(s.upper())\n",
    "unit_tests": repr({"input": "abc", "output": "ABC"}),
    "source_dataset": "org/io",
    "sha": "abc",
    "harvested_at": "2026-01-01",
}
sha_ast = gh._record_surface_sha(dict(rec))
gh._apply_verifier_strategies({"python": {"verifier": "python_io_exec"}})
sha_io = gh._record_surface_sha(dict(rec))
print("surface sha under default:", sha_ast)
print("surface sha under io_exec:", sha_io, " identical:", sha_ast == sha_io)
print("unknown field on record? executed_test_stats present:", "executed_test_stats" in rec)
print("taxonomy count:", len(gh._KNOWN_STATUS_CODES), " schema:", gh.SCHEMA_VERSION)
print("HARVESTER_VERSION:", gh.HARVESTER_VERSION)
print("defaults:", gh.FRESHNESS_STRATEGIES, " io_exec in values:", "io_exec" in set(gh.FRESHNESS_STRATEGIES.values()))
# reset seam
gh._apply_verifier_strategies({"python": {"verifier": "python_ast_exec"}})
