# Kaggle dataset source implementation plan

## First release

Add Kaggle as an opt-in source for public datasets. Keep existing profiles on Hugging Face by default. Support pinned Kaggle dataset versions and explicitly selected CSV, JSONL, and Parquet files. Start with a small set of known datasets to verify ingestion before enabling bounded catalog search. Competition data, private datasets, and notebook outputs are outside the first release.

## Implementation sequence

1. **Define the provider boundary.** Separate catalog discovery, revision and file resolution, and row loading from the shared harvest pipeline. Wrap the existing Hugging Face behavior first and run its regression tests. Preserve existing Hugging Face keys in SQLite and provenance sidecars. Use provider-qualified keys for new sources and verify that state and exclusion ledgers keep providers distinct.
2. **Implement pinned Kaggle reads.** Use the official Kaggle client for discovery and KaggleHub for versioned file access. Make the dependency optional. Resolve each `owner/dataset` to a specific version and file before ingestion. Record the provider, dataset ID, version, file path, checksum, original URL, and declared license or its absence. Keep downloads bounded and cached by version and file. Surface authentication, access, and format failures through existing reporting and retry rules. [Kaggle CLI](https://github.com/Kaggle/kaggle-cli) · [KaggleHub](https://github.com/Kaggle/kagglehub)
3. **Reuse existing gates.** Pass parsed rows through schema validation, license decisions, staging, deduplication, split assignment, and the export gate. Preserve upstream split roles where they exist. Treat unsplit files as eligible for the configured split policy. Compare targets across providers so a Kaggle mirror cannot inflate corpus yield or introduce train/eval overlap.
4. **Pilot and expand discovery.** In a separate scratch output and state database, pilot a small pinned set across existing categories. Record discovered candidates, downloads, valid rows, unique eligible rows after comparison with Hugging Face, and rejection reasons. Once the pilot passes, add opt-in category searches with explicit result and download limits.

## Acceptance criteria

- Existing Hugging Face profiles and state pass regression checks with Kaggle disabled and its dependency absent.
- Tests cover pinned versions, provider key collisions, retries, changed versions, unsupported files, missing licenses, access failures, and cross-provider duplicates.
- Rerunning the same version is idempotent. A newer version follows the existing replacement rules and leaves no stale rows in materialized views.
- The scratch pilot produces a reviewable inventory, reconciled train/eval counts, and a passing export gate for accepted rows. Use measured unique yield and rejection reasons to decide whether to expand discovery.

## Stretch goals

| Source | Proposed follow-up |
| --- | --- |
| OpenML | Add curated tabular datasets by stable dataset ID, then add filtered discovery if pilot datasets fit the harvester’s schemas. Carry dataset version, license metadata, and any selected task split into provenance. [OpenML datasets API](https://openml.github.io/openml-python/latest/reference/datasets/) |
| Zenodo | Add curated version-specific records and selected files first. Capture record ID, DOI, file checksum, and declared access and license metadata. Add catalog discovery if supported research files produce enough eligible rows. [Zenodo REST API](https://developers.zenodo.org/) |
