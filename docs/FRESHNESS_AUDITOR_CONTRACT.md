# `dataset_freshness_auditor` — what the hook is and what a real one needs

The harvester has a **built-in** freshness check for Python records. It also
optionally calls an **external** package, `dataset_freshness_auditor`, if that
package is importable. The package is not part of this repo and is not
installed; the tests exercise the hook with a contract-plausible stub.

So "the dataset freshness check for code datasets" already exists — the
external hook is an *optional replacement/extension*, not the check itself.

## 1. What the module imports

At module import (`gemma_dataset_harvester.py:235-255`):

```python
from dataset_freshness_auditor.scripts.audit_and_revise import audit_python_record
from dataset_freshness_auditor.scripts.multilang_auditors import audit_java_record
# separate try-block:
from dataset_freshness_auditor.scripts.audit_and_revise import revise_python_record
```

If the first import fails, `HAS_FRESHNESS_AUDITOR = False` and every code path
uses the built-in behavior. `revise_python_record` is optional even when the
audit imports succeed.

## 2. Behavior with and without the package

| Path | Without the package (current) | With the package |
|---|---|---|
| Python freshness | built-in AST deprecation scan (`_python_deprecation_reasons`) | `audit_python_record(...)`; status `"FRESH"` means pass |
| Java freshness | **no built-in fallback** — passes as fresh | `audit_java_record(...)` |
| Python revision | built-in stdlib codemods | `revise_python_record(...)` preferred; built-in codemod only if the call fails |

The Java gap is a named residual (A-1 #2): without the package, Java records are
not freshness-audited at all. The live Python smoke run is unaffected.

## 3. Contract a real package must satisfy

`audit_python_record(record, deprecated_symbols=<set/list>, run_strict_deprecation_check=False)`
→ `(status, reasons)`, where `status == "FRESH"` means the record passes and
`reasons` is a list of human-readable strings.

`audit_java_record(record)` → `(status, reasons)`, same convention.

`revise_python_record(record, deprecated_symbols=<set/list>)`
→ a revision result the harvester coerces via
`_coerce_external_revision_result`; the positional-only call
`revise_python_record(record)` is tried as a fallback for older signatures.
A successful call is authoritative even when it revises nothing; an exception
from both shapes counts as one failure and degrades to the built-in codemod.

The package must be importable as a top-level package named
`dataset_freshness_auditor` with those two module paths. No other coupling.

## 4. Recommendation (2026-11-29)

- **Keep the stub for the current cycle.** The built-in Python check is what the
  live run will exercise; the external hook is optional.
- **Do not build a package just to satisfy the hook.** If you want an external
  auditor later, the contract above is the whole surface; a small package with
  the three functions is enough, and it can be tested by dropping it on
  `PYTHONPATH` exactly as `tests/test_remediation_r15.py::_write_stub_package`
  does.
- **Record the Java gap** as a residual until either the package exists or a
  built-in Java freshness check is written.
