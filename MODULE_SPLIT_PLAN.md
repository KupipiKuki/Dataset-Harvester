# Module split plan (D1)

Status: **proposed, not started.** This is the recorded plan the auditor's D1
suggestion asks for; the split itself is a separate architectural task and is
deliberately not bundled with R-16 (it would churn 609 tests and 13 frozen
probes for no functional gain).

Current state: `gemma_dataset_harvester.py` is **5,810 lines**, a single module
with `run()` at the bottom and `if __name__ == "__main__"`.

## 1. The hard constraint: monkeypatch seams

The suite patches the module object by name, e.g.:

```python
monkeypatch.setattr(gh, "HfApi", lambda: _Catalog(...))
monkeypatch.setattr(gh, "hf_load_dataset", _sim_loader(...))
monkeypatch.setattr(gh, "ask_gemma_schema_map", _sim_llm(...))
```

If `harvest_category` moves to `harvester.pipeline` and calls
`harvester.pipeline.HfApi`, then patching `gh.HfApi` stops working and dozens of
tests fail for the wrong reason. **A naive file split is therefore a breaking
change.**

Two acceptable designs:

- **A. Seam module (recommended).** One module, `harvester/seams.py`, owns every
  name the tests patch (`HfApi`, `hf_load_dataset`, `ask_gemma_schema_map`,
  `RUN_PARALLEL_SETTINGS`, `FRESHNESS_STRATEGIES`, `SCHEMA_CACHE_READS_ENABLED`,
  `HAS_FRESHNESS_AUDITOR`). Pipeline code calls `seams.HfApi` (attribute lookup
  at call time, never `from seams import HfApi`). The top-level
  `gemma_dataset_harvester.py` re-exports the same names, so `setattr(gh, ...)`
  and `setattr(seams, ...)` are the same object only if the shim re-exports the
  module attributes dynamically — so the shim must be a module that points at
  `seams` (e.g. `gh.HfApi = seams.HfApi` on reassignment is not enough; use a
  small proxy or have tests target `seams`). **Decision needed:** either update
  the test patch targets to `seams` (a large but mechanical test edit, allowed
  only as a sanctioned deviation) or keep a compatibility proxy.
- **B. Facade with late binding.** Keep `gemma_dataset_harvester.py` as the
  facade; submodules call `import gemma_dataset_harvester as gh; gh.HfApi` at
  call time. Circular imports are avoided because the facade only imports
  submodules lazily inside `run()`. This preserves every existing patch target
  with no test edits, at the cost of a deliberate import-time cycle guard.

Recommendation: **B** for the first split (zero test churn), then migrate to
**A** only if the late-binding indirection becomes painful.

## 2. Target layout

| Module | Contents | Approx. lines |
|---|---|---|
| `harvester_config.py` | constants, `validate_config`, `derive_max_chars`, verifier registries + wiring, license policy, `DEPRECATED_SYMBOLS` | ~700 |
| `harvester_state.py` | `HarvesterStateDB`, schema/migrations, status taxonomy, dead letters, schema cache, `needs_harvest` | ~900 |
| `harvester_code.py` | `slice_python_functions`, codemods, freshness, `normalize_row`, content hashes | ~800 |
| `harvester_corpus.py` | staging, `_atomic_write_jsonl`, compaction, split ownership, purge, manifest, `.tmp` sweep | ~900 |
| `harvester_hub.py` | `HfApi` use, rank sources, discovery, stream open/re-open, exceptions | ~600 |
| `harvester_llm.py` | Gemma client, chat completion, schema-map prompt/parse/repair, timeout | ~500 |
| `harvester_revise.py` | revision stage, quarantine queue, codemods application, reintegration, `records_saved` | ~600 |
| `harvester_ops.py` | run lockfile, recovery CLI helpers, `--unlock`, dead-letter inventory | ~300 |
| `harvester_cli.py` | argparse, `run()`, orchestration, manifest assembly | ~500 |
| `gemma_dataset_harvester.py` | facade: re-exports the public surface; `__main__` delegates to `harvester_cli` | ~50 |

(Line counts are estimates; the sum is the current module, not additional code.)

## 3. Staged execution (one commit per stage, tests green at every stage)

0. **Skeleton + facade.** Add the empty modules and a facade that re-exports the
   current module. Move nothing. Gate: 609 passed, pyflakes, probes, tree audit.
1. **Pure constants/config.** Move `harvester_config.py`; keep names re-exported.
2. **Code slicing/normalize** (`harvester_code.py`) — the most test-dense area;
   do it while the seams are still simple.
3. **Corpus/staging/compaction** (`harvester_corpus.py`).
4. **State DB** (`harvester_state.py`).
5. **Hub discovery** (`harvester_hub.py`).
6. **LLM/schema** (`harvester_llm.py`).
7. **Revise** (`harvester_revise.py`).
8. **Ops/CLI** (`harvester_ops.py`, `harvester_cli.py`); the facade becomes thin.

Every stage: full suite, `pyflakes`, probes both modes, tree audit, and a real
`run(--workers 4)` smoke to prove the seams still bind. No behavior change, no
new dependencies, no test edits unless a stage explicitly records a sanctioned
patch-target migration.

## 4. Acceptance for the split task

- 609 tests still pass (count may grow, never shrink below the R-16 baseline).
- `python gemma_dataset_harvester.py --help` and `run()` are byte-compatible in
  behavior; the manifest shape is unchanged.
- Probes 0/13, sentinel exit 0.
- No import cycle at module import time; `python -c "import gemma_dataset_harvester"`
  is clean and fast.
- The speed leg still passes on both trees.
- Coverage does not regress below 99% for the moved code.

## 5. Why not now

The live path is being validated against a real Hub/model; a 5,810-line move
would invalidate that validation and turn every stack trace into a new file.
Finish the live smoke, then schedule the split as its own handoff with the
staged gates above.
