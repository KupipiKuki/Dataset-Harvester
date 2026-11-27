# Gemma Local Dataset Harvester for NCM Specialist Roster

Automated local dataset discovery, deduplication, schema mapping, freshness auditing, and leak-free train/eval splitting for Next-Concept Modeling (NCM) specialists.

## Contents
- `categories.yaml` — Declarative expert category roster (Physics, Chemistry, Biology, Electrical, Power Systems, Python, Java) and local Gemma endpoint config.
- `gemma_dataset_harvester.py` — End-to-end harvester querying top-20 downloaded, liked, and trending HuggingFace datasets, tracking upstream `sha`/`last_modified` in SQLite, mapping columns via local Gemma, slicing Python ASTs, and writing zero-leakage `train.jsonl` / `eval.jsonl` / `quarantine.jsonl`.
- `tests/test_harvester.py` — Self-contained mock unit test suite (with a local mock OpenAI-compatible Gemma HTTP server and mock HuggingFace API) verifying deduplication, update detection, AST slicing, quarantine routing, and leak-free splits.

## Quickstart
```bash
pip install -r requirements.txt
pytest tests/test_harvester.py -v
```

### Run Against Local Gemma (Ollama)
```bash
ollama pull gemma3:12b
python gemma_dataset_harvester.py --config categories.yaml --category python
```
