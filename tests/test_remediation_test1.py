"""Regression tests for post-closure task TEST-1 (probe sentinel exit semantics).

`qa_qc/probe_findings.py` reproduces the original audit's 13 defect
probes and owns TWO deliberately different exit contracts:

- DEFAULT mode: exit 0 only while ALL 13 defects still reproduce (the
  pre-remediation state). Once every fix has landed, all probes print
  INFO and the run exits 1 — that nonzero exit is the EXPECTED
  post-remediation state, which is exactly why CI must never gate on
  this mode (the module docstring says so in as many words).
- ``--expect-fixed``: the R-16 regression sentinel. The assertion is
  INVERTED — exit 0 only when all 13 probes print INFO (zero
  BUG-CONFIRMED lines); any re-confirmed defect makes the run exit 1.
  This is the mode CI gates on.

Durable ruling D4 left pinning these semantics in the pytest suite
optional; owner decision D-10 adopted it (post-closure task TEST-1;
iteration 2 added the re-confirm pin after the auditor showed the first
four tests leave one failure mode uncovered). Every hazard D-10 guards
against has exactly one owning test:

- INVERSION (the sentinel exits 1 in the all-fixed state, or default
  mode exits 0 there): owned by the C1/C2 pair —
  test_default_mode_exits_one_after_all_fixes and
  test_sentinel_exits_zero pin the two modes' DISTINCT codes in the
  fixed state.
- BOTH-CODES-AGREE (a refactor makes the two modes return the same
  code): owned by test_sentinel_inverts_the_default_exit's relation
  assert.
- WORDING (the sentinel's self-description is lost or reworded away):
  owned by test_sentinel_output_states_the_inverted_contract, plus the
  failure-wording asserts in the re-confirm test below.
- SENTINEL-IGNORES-EVIDENCE (the sentinel branch degenerates into an
  unconditional ``sys.exit(0)``): the codes stay distinct and every
  fixed-state string stays intact, so ALL of the above still pass while
  the CI gate goes blind — owned by
  test_sentinel_exits_one_when_a_defect_reconfirms, which manufactures
  a REAL re-confirmed defect (the P2b async-slicer revert applied to a
  temp-repo copy of the module) and demands the sentinel answer with
  exit 1 and its regression wording.

The tests drive the probe script the way CI does — OUT OF PROCESS via
``subprocess.run([sys.executable, <script>, ...])`` — so they observe
the real ``sys.exit`` boundary, not an import-time emulation. The
script path is resolved from ``__file__`` (never the test's cwd) and
the probe script self-anchors its repo the same way, so the tests are
cwd-independent. The probe is offline, reads only the repo, and writes
only to OS temp directories; the assertions are on exit codes, the
summary/sentinel lines, and the per-probe line count — never on timing.

Non-vacuity: the fixed-state pins assert the OBSERVED contract (verified
by hand: default run exits 1 printing 13x [INFO] + "PROBES COMPLETE:
0/13 suspected defects confirmed."; sentinel run exits 0 printing
"SENTINEL: all probes fixed (0 confirmed) - exit 0"). The re-confirm
pin's non-vacuity was EXECUTED (iteration 2, outside the repo): against
a temp copy of the probe whose sentinel branch is an unconditional
``sys.exit(0)``, the new test's assertion logic FAILS on the return
code while the SAME logic passes against the real probe (observed
output recorded in qa_qc/reports/TEST-1_iter1_coder.md, iteration-2
section) — the pin really would catch the neuter.
"""

import subprocess
import sys
from pathlib import Path
from typing import List

import pytest

# Absolute, cwd-independent path to the probe script (the test may be
# invoked from any directory; the probe script likewise self-anchors
# its repo root when no explicit path argument is given).
PROBE_SCRIPT = Path(__file__).resolve().parents[1] / "qa_qc" / "probe_findings.py"

# CI-grade ceiling for each probe run (fixed-state and re-confirm
# alike); a healthy run takes ~3s, the ceiling exists only to fail
# loudly instead of hanging forever.
PROBE_TIMEOUT_SECONDS = 180

# The documented contract strings (probe_findings.py, tail of module):
# the default-mode summary and the sentinel's inverted-exit line.
DEFAULT_SUMMARY_LINE = "PROBES COMPLETE: 0/13 suspected defects confirmed."
SENTINEL_OK_LINE = "SENTINEL: all probes fixed (0 confirmed) - exit 0"

# 13 probes: P1a/P1b/P1c, P2a/P2b, P3, P4, P5 x3 statuses, P6, P7, P8.
PROBE_COUNT = 13


class ProbeRun:
    """One out-of-process probe invocation's observable outcome."""

    def __init__(self, argv: List[str], returncode: int, stdout: str, stderr: str) -> None:
        self.argv = argv
        self.returncode = returncode
        self.stdout = stdout
        self.stderr = stderr

    def info_lines(self) -> List[str]:
        """The per-probe result lines that report() printed as INFO."""
        return [line for line in self.stdout.splitlines() if line.startswith("[INFO]")]

    def __repr__(self) -> str:  # pragma: no cover - pytest failure display aid
        return f"ProbeRun(argv={self.argv!r}, returncode={self.returncode!r})"


def _run_probe(*args: str) -> ProbeRun:
    """Run the probe script the way CI does: fresh interpreter, output
    captured, exit code observed (check=False — the exit code IS the
    assertion target here; a nonzero default-mode run is expected)."""
    completed = subprocess.run(
        [sys.executable, str(PROBE_SCRIPT), *args],
        capture_output=True,
        encoding="utf-8",
        errors="replace",
        timeout=PROBE_TIMEOUT_SECONDS,
        check=False,
    )
    return ProbeRun([*args], completed.returncode, completed.stdout, completed.stderr)


@pytest.fixture(scope="module")
def default_run() -> ProbeRun:
    """One default-mode probe run, shared by this module's tests."""
    return _run_probe()


@pytest.fixture(scope="module")
def sentinel_run() -> ProbeRun:
    """One --expect-fixed probe run, shared by this module's tests."""
    return _run_probe("--expect-fixed")


def test_default_mode_exits_one_after_all_fixes(default_run: ProbeRun) -> None:
    """Default mode, post-remediation: exit 1 with all 13 probes
    printing INFO and the zero-confirmed summary. CI must never gate on
    this mode — and this test documents why: the correct state exits
    NONZERO."""
    assert default_run.returncode == 1, (
        f"default-mode probe exit {default_run.returncode} (stdout:)\n"
        f"{default_run.stdout}\n(stderr:)\n{default_run.stderr}"
    )
    assert DEFAULT_SUMMARY_LINE in default_run.stdout
    assert len(default_run.info_lines()) == PROBE_COUNT
    assert "[BUG-CONFIRMED]" not in default_run.stdout


def test_sentinel_exits_zero(sentinel_run: ProbeRun) -> None:
    """The CI-gated sentinel: exit 0 exactly when every probe prints
    INFO, with the sentinel's own success line on stdout."""
    assert sentinel_run.returncode == 0, (
        f"--expect-fixed probe exit {sentinel_run.returncode} (stdout:)\n"
        f"{sentinel_run.stdout}\n(stderr:)\n{sentinel_run.stderr}"
    )
    assert SENTINEL_OK_LINE in sentinel_run.stdout
    assert "[BUG-CONFIRMED]" not in sentinel_run.stdout


def test_sentinel_inverts_the_default_exit(default_run: ProbeRun, sentinel_run: ProbeRun) -> None:
    """The BOTH-CODES-AGREE class, pinned as a RELATION: a refactor that
    makes the two modes return the same code — both 1 (the sentinel
    re-inverted onto default semantics, so CI "passes" while defects
    reproduce) or both 0 (default mode neutered) — fails here, because
    the two shared fixture runs must observe their distinct contracts.
    This test does NOT cover the sentinel-ignores-evidence class: a
    sentinel branch that is an unconditional ``sys.exit(0)`` keeps the
    codes distinct (default still exits 1) and passes here while the
    gate goes blind — that class is owned by
    test_sentinel_exits_one_when_a_defect_reconfirms."""
    assert default_run.returncode == 1
    assert sentinel_run.returncode == 0
    assert default_run.returncode != sentinel_run.returncode


def test_sentinel_output_states_the_inverted_contract(sentinel_run: ProbeRun) -> None:
    """The pin is on the DOCUMENTED contract, not an incidental string:
    the sentinel's success output names the expectation itself — that
    all probes are fixed and that zero were confirmed."""
    out = sentinel_run.stdout
    assert "SENTINEL:" in out
    assert "all probes fixed" in out
    assert "0 confirmed" in out


def test_sentinel_exits_one_when_a_defect_reconfirms(tmp_path: Path) -> None:
    """The SENTINEL-IGNORES-EVIDENCE class (auditor iteration-1 gap): a
    sentinel branch that degenerates into an unconditional
    ``sys.exit(0)`` keeps every exit code distinct and every fixed-state
    string intact, so the four fixed-state pins above all still pass
    while the CI gate stops gating. This test manufactures a REAL
    re-confirmed defect and demands the sentinel notice it: the module
    copy in ``tmp_path`` gets the P2b async-slicer revert
    (AsyncFunctionDef dropped from the slicer's node types), the REAL
    probe script runs against that temp repo with --expect-fixed, and
    the run must exit 1 with exactly one BUG-CONFIRMED line (P2b), 12
    INFO lines, the 1/13 summary and the sentinel's regression
    wording."""
    # Build the temp "repo": only the mutated module is needed — the
    # probe inserts this dir at sys.path[0] and imports the module from
    # here (no __init__.py required for a plain import).
    module_src = PROBE_SCRIPT.parents[1] / "gemma_dataset_harvester.py"
    module_text = module_src.read_text(encoding="utf-8")
    old = "isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef))"
    new = "isinstance(node, ast.FunctionDef)"
    # Fail LOUDLY on source drift: the P2b revert must apply exactly
    # once, or this test would be re-confirming a no-op (vacuous).
    assert module_text.count(old) == 1, (
        "P2b mutation target not found exactly once in "
        "gemma_dataset_harvester.py — source drifted; re-anchor this pin"
    )
    (tmp_path / "gemma_dataset_harvester.py").write_text(
        module_text.replace(old, new), encoding="utf-8"
    )

    # The REAL probe script, pointed at the temp repo as an explicit
    # repo dir (the sentinel-ignores-evidence failure-mode pin).
    reconfirm_run = _run_probe(str(tmp_path), "--expect-fixed")

    assert reconfirm_run.returncode == 1, (
        f"--expect-fixed exited {reconfirm_run.returncode} despite a "
        f"re-confirmed defect — the sentinel ignores evidence "
        f"(stdout:)\n{reconfirm_run.stdout}\n(stderr:)\n{reconfirm_run.stderr}"
    )
    bug_lines = [
        line for line in reconfirm_run.stdout.splitlines()
        if line.startswith("[BUG-CONFIRMED]")
    ]
    assert len(bug_lines) == 1 and "P2b" in bug_lines[0], (
        f"expected exactly one [BUG-CONFIRMED] P2b line, got {bug_lines!r}"
    )
    info_lines = [
        line for line in reconfirm_run.stdout.splitlines()
        if line.startswith("[INFO]")
    ]
    assert len(info_lines) == PROBE_COUNT - 1
    assert "PROBES COMPLETE: 1/13" in reconfirm_run.stdout
    # The sentinel's failure wording (probe_findings.py's regression
    # arm) — the pin targets the regression sentence, not just the code.
    assert "regression" in reconfirm_run.stdout
    assert "1 probe(s) re-confirmed" in reconfirm_run.stdout
