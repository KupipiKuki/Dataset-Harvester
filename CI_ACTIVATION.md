# CI activation checklist

**Activated 2026-11-30.** Remote: `https://github.com/KupipiKuki/Dataset-Harvester`
(public, Apache-2.0 from the initial commit). The local history was pushed as
**`main`**; the temporary `master` branch used for the first push was deleted and
`main` is the repository default. Workflow: `.github/workflows/ci.yml` (triggers on
every push and pull request).

**First run: SUCCESS** — [run 46328096542](https://github.com/KupipiKuki/Dataset-Harvester/actions/runs/46328096542)
completed green: `lint`, `test (3.11)`, `test (3.13)`, `test (3.14)`, and `speed`
(best-of-3) all succeeded. This satisfies the R-16 acceptance clause **C1 "CI
green on push"**, previously "static + local-equivalent". Evidence is recorded in
`qa_qc/cycle_log.md` under the CI activation entry.

The previous state (recorded 2026-11-29) was: local repository only, audit chain
through `e1f3c40` (R-16 `12e46db`), no remote, GitHub Actions never executed —
the one R-16 acceptance clause that only a push can satisfy.

## 1. Create the remote repository

Create an empty repository on your host (GitHub is assumed below; GitLab is the
same shape). Do **not** initialize it with a README, because the local history
already exists.

## 2. Add the remote and push

```powershell
git remote add origin <REMOTE_URL>
git push -u origin master
```

If the default branch is not `master`, push it explicitly:

```powershell
git branch --show-current
git push -u origin <branch>
```

## 3. Watch the first run

`.github/workflows/ci.yml` runs, per push/PR:

| Job | What it proves |
|---|---|
| `lint` | `pyflakes` on the module, tests, probes |
| `test` (matrix 3.11 / 3.13 / 3.14) | install `-e ".[dev]"`; probe sentinel `--expect-fixed`; coverage gate `--fail-under=85`; both freshness worlds (default and stub `dataset_freshness_auditor`) |
| `speed` | best-of-3 `-m parallel_speed` attempts (the only timing gate) |

The test matrix legs now run `-m "not parallel_speed"`, so the wall-clock test is
executed only by the dedicated best-of-3 job. This removes six single-shot timing
samples per push and the runner-jitter flake risk the auditor noted.

## 4. First-run risks to expect

- **Python 3.14 availability.** `actions/setup-python@v5` may lag a brand-new
  patch release. If the 3.14 cell cannot resolve, either wait for the action's
  manifest to catch up or temporarily drop 3.14 from the matrix; 3.11/3.13 are
  the supported floors.
- **`pip install -e ".[dev]"` on 3.14.** `datasets` 5.2.0 / `pyarrow` 26.0.1 have
  cp314 wheels (recorded in `pyproject.toml`); a missing wheel fails the install
  step, not the code.
- **Shared-runner timing.** The speed job is best-of-3 by design; if all three
  attempts fail on a noisy runner, that is the known R-14 timing residual, not a
  code regression. Do not edit `_SIM_LLM_MS`, the 3.0 threshold, or the worker
  count to make it pass.
- **No network tests.** The suite is hermetic; no secrets or model endpoint are
  needed in CI. The local Ollama server is not used there.

## 5. After a green run

- Update the R-16 acceptance record: **C1 "CI green on push"** moves from
  "static + local-equivalent" to actually executed. The evidence is the run URL
  and its logs; attach them to the cycle log.
- If a cell fails for an environmental reason (e.g. 3.14 not yet available),
  record the exclusion and keep the remaining matrix honest rather than marking
  C1 green.

## 6. If you use a non-GitHub host

The workflow is portable except for the `actions/*` steps. On GitLab, translate
to `.gitlab-ci.yml`; on a self-hosted runner, keep the same three stages
(lint, matrix test with both worlds, best-of-3 speed). The commands in the
`run:` blocks are plain shell and do not depend on GitHub.
