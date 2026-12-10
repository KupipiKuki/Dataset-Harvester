# OpenML and Zenodo — initial investigation

**Date:** 2026-12-09. **Status:** investigation only — no code, no config, no
commit beyond this note. **Method:** read-only queries against the public APIs
(no credentials used).

---

## 1. Why these two

They were the stretch goals in `KAGGLE_IMPLEMENTATION_PLAN.md`, and the smoke
work in December established the shape that actually matters: **a source is
good if it is versioned, licensed, and row-shaped.** Kaggle passed the first
two and failed the third for non-competition content. These two were worth
checking against the same test.

---

## 2. OpenML — fits the shape, not the content

**Access:** `https://www.openml.org/api/v1/json/…`. No auth for public data.

**Metadata available:**

| Field | Example (dataset 61) | Meaning for us |
|---|---|---|
| `did` | `61` | Stable numeric dataset id |
| `version` | `1` | Pinned version |
| `licence` | `Public` | Licence field (free-text, not a controlled vocabulary) |
| `md5_checksum` | `ad484452…` | Integrity |
| `url` | `https://openml.org/data/v1/download/61/iris.arff` | Direct file |
| `default_target_attribute` | `class` | Target column |
| `format` | `ARFF` | File format |
| `visibility` / `status` | `public` / `active` | Access |

**Content:** ARFF — `@attribute` declarations plus comma-separated rows, with a
`%` comment header carrying provenance. Confirmed on `iris` (a classic tabular
dataset) and on a second id that turned out to be an XML *run record*, not a
dataset — ids are not all datasets.

**Assessment:** OpenML passes versioning, licensing, and checksums, and its
records are trivially pinnable (`did` + `version` + file). But **the content is
numeric/tabular ML data.** It has no code and no prose. The harvester's
`normalize_row` needs a `target_col` holding text; an ARFF table would need a
conversion layer (AFRA → text records) and would still be the same
human-behaviour/tabular class as Kaggle.

**Verdict: LOW priority.** Good plumbing, weak content for this corpus's
purpose. Worth revisiting only if a tabular specialist is ever wanted.

---

## 3. Zenodo — the more promising of the two

**Access:** `https://zenodo.org/api/records…`. No auth for reading; **auth
raises the page limit** (see §3.3) — this is the one place the credential you're
setting up actually matters.

**Metadata available (per record):**

| Field | Example | Meaning for us |
|---|---|---|
| `id` | `23332097` | Stable numeric record id |
| `doi` | `10.5281/zenodo.23332097` | Citable identity |
| `metadata.version` | present on versioned records | Pinned version |
| `metadata.license.id` | `cc-by-4.0` | **Controlled vocabulary** — directly usable by the allowlist |
| `metadata.access_right` | `open` / `restricted` / `embargoed` | Rights qualification |
| `metadata.resource_type` / `upload_type` | `dataset`, `software`, `publication`, `image`, `video`, `lesson`, `other` | **Controlled type vocabulary — a first-class discovery filter** |
| `files[].key` / `.size` | `train.jsonl`, `68552319` | Selected file + size |
| `files[].checksum` | `md5:3a16772b…` | Integrity |
| `files[].links.self` | download URL | Bounded download |

**Structural discovery filter (verified 2026-12-09).** Zenodo's search accepts
`type:<vocab>` in the query string, which is better than filtering on file
extension:

| Query | Total |
|---|---|
| `type:dataset` | **815,102** — far too broad alone |
| `type:dataset AND jsonl` | **568** — the narrow, harvestable slice |
| `type:software` | 361,668 — code, but mostly zipped packages |
| `type:dataset AND language:eng` | 136,396 |

So a Zenodo source should filter by `type:dataset` **plus** an extension/size
ceiling, not by extension alone.

**Content — classified across five real searches (25 records each, no sort):**

| Query | Extensions found | Licences | Size range |
|---|---|---|---|
| `software source code` | pdf 16, zip 7, gz 3, tgz 1 | cc-by-4.0 ×20, mit, apache2 | 19 KB – 110 MB |
| `python package source` | zip 52, `.m` 23, csv 6, pdf 6, tif 4 | cc-by, mit, cc-zero, gpl | 167 B – **25.5 GB** |
| `text corpus dataset` | wav 71, pdf 40, docx 33, zip 16, csv 6 | cc-by ×19, cc-by-nc ×3 | 685 B – **15.5 GB** |
| `instruction dataset jsonl` | **jsonl 12**, zip 30, csv 9 | cc-by ×19, cc-zero, "other-open" | 3.8 KB – **23 GB** |
| `arxiv preprint pdf` | zip 12, pdf 9, json 2, txt 1 | cc-by, gpl, mit | 889 B – 210 MB |

**This is the key finding: Zenodo carries real row-shaped corpora** — 12 genuine
`.jsonl` files in one sample alone — under a controlled licence vocabulary. It
is mixed with PDFs, audio, and DOCX, and file sizes span six orders of
magnitude.

### 3.1 What maps cleanly onto the harvester

- Stable id + DOI + version → the `DatasetSource` pin (same shape Kaggle uses:
  `record/version/file`)
- `license.id` → a controlled value the existing `license_allowlist` can match
  directly, unlike Kaggle's operator-declared free text
- `access_right` → a real rights signal (restricted/embargoed are visible
  *before* download — better than Kaggle, where access failure is only known on
  fetch)
- `files[].checksum` → provenance checksum, as Kaggle provides via its own check

### 3.2 What needs deciding

- **Format coverage.** Zenodo files are arbitrary: `.jsonl`/`.csv` fit today;
  `.zip`/`.tar`/`.gz` need extraction; `.pdf`/`.docx` need text extraction (a
  new capability, not a source adapter). **A source adapter alone is not enough
  for most of Zenodo** — the honest scope is "Zenodo, restricted to formats the
  harvester already reads".
- **Size.** 23–25 GB files exist. Kaggle already taught this lesson (no
  streaming; whole file downloaded). Zenodo needs a **size ceiling in config**,
  not just operator discipline.
- **Search quality.** Zenodo's search returns *preprints* for dataset queries;
  filtering by file extension / resource type will be necessary, and that
  metadata (`resource_type`) should be used at discovery time.

### 3.3 Credentials — where they actually matter

The Zenodo docs state "All API access requires an access token", but **observed
behaviour is more permissive**: unauthenticated public reads returned 200
throughout this investigation. The real constraint is the page size —
unauthenticated `size` is capped at **25**:

> "Page size cannot be greater than 25. Please use authenticated requests to
> increase the limit to 100."

Authenticated requests raise it to **100** (the documented maximum). So unlike
Hugging Face — where the token changed nothing observable — **a Zenodo token
triples the discovery page size** (25 → 100) and is therefore worth having for
pagination through a large result set. Personal access tokens are scoped
(`deposit:write`, `deposit:actions`); **read-only use needs neither scope**, so
a token created for harvesting should be treated as read-only and must never be
given deposit scopes.

---

## 4. Recommendation

| Source | Fit | Recommendation |
|---|---|---|
| **OpenML** | Shape ✓, content ✗ (tabular only) | Defer. Revisit only for a tabular specialist. |
| **Zenodo** | Shape ✓, content ✓ **if type+format restricted** | **Build, scoped to `type:dataset` records carrying row-shaped formats** (`.jsonl`, `.csv`, optionally `.parquet`), with a **size ceiling**, using `license.id` and `access_right` for rights, and the **structural `type:` filter** at discovery. |

**Suggested task shape for Zenodo (when you're ready):** a `ZenodoSource`
behind the existing `DatasetSource` seam, pinned by `record-id` + `file`, which
is structurally the same work KAGGLE-2 did — the seam already exists, so this is
a known-cost adapter rather than new architecture. The genuinely new pieces are
the **file-extension allowlist** and the **size ceiling** at discovery.

**Not recommended:** attempting PDF/DOCX/zip text extraction as part of a source
adapter. That is a separate capability with its own quality problems (and, per
the interim contract, a QAQC concern rather than a harvester one).

---

## 5. Evidence

Read-only probes run 2026-12-09 (not committed; local scripts under
`C:\Users\jmc53\AppData\Local\Temp\opencode\`):

- OpenML `data/list`, `data/61`, and two file downloads (ARFF + one XML run record)
- Zenodo record search at `size` 5/10/25 (200) and 40/100 (400, limit message),
  plus five extension/licence classification searches
